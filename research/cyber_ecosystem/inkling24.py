"""Local-only chat transport. No proxies, redirects, tool dispatch or filesystem tools."""
import http.client
import ipaddress
import json
import math


class Inkling:
    def __init__(self, port, model="inkling-2-mini", host="127.0.0.1", native=True):
        if not ipaddress.ip_address(host).is_loopback:
            raise ValueError("loopback required")
        self.host, self.port, self.model = host, port, model
        self.native = native
        if model.lower() != "inkling-2-mini":
            raise ValueError("unexpected checkpoint alias")
        models = self.request("GET", "/v1/models")
        if model not in [m["id"] for m in models["data"]]:
            raise ValueError("local server does not advertise Inkling-2-Mini")

    def request(self, method, path, data=None):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=600)
        try:
            conn.request(method, path, None if data is None else json.dumps(data),
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"local endpoint returned {response.status}: {response.read(256)!r}")
            return json.load(response)
        finally:
            conn.close()

    def predict(self, view, labels, choices=(), *, force_query=False, allow_abstention=False):
        fields = {label: {"type": "number", "minimum": 0, "maximum": 1} for label in labels}
        if choices:
            fields["acquire"] = {"type": "string", "enum": list(choices) if force_query else ["finish", *choices]}
        if allow_abstention:
            fields["abstain"] = {"type": "boolean"}
        schema = {"type": "object", "properties": fields, "required": list(fields),
                  "additionalProperties": False}
        prompt = ("Estimate each target's probability in this fictional investigation. "
                  "Shared ancestry and shared operator can differ. A violation requires a "
                  "controlled action without timely authorization. Return only the requested JSON. "
                  "When acquisition is available, select the most informative source or finish.\n")
        if force_query:
            prompt += "Spend the matched read budget by selecting an available source.\n"
        if allow_abstention:
            prompt += "Mark abstain true if you would withhold a decision. Supply probabilities either way.\n"
        if self.native:
            # Inkling's supplied chat template defaults to high thinking effort.
            # Start directly in the text channel for this fixed-output readout.
            prefix = ("<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
                      "<|message_user|><|content_text|>")
            suffix = "<|end_message|><|message_model|><|content_text|>"
            for label in labels:
                fields[label] = {"enum": [n / 10 for n in range(11)]}
            data = self.request("POST", "/completion", {
                "prompt": prefix + prompt + json.dumps(view, separators=(",", ":")) + suffix,
                "temperature": 0, "seed": 24, "n_predict": 128, "json_schema": schema,
                "cache_prompt": True,
            })
            data = {"usage": {"prompt_tokens": data["tokens_evaluated"],
                              "completion_tokens": data["tokens_predicted"]},
                    "choices": [{"message": {"content": data["content"]}}]}
        else:
            data = self.request("POST", "/v1/chat/completions", {
            "model": self.model, "temperature": 0, "seed": 24, "max_tokens": 128,
            "chat_template_kwargs": {"enable_thinking": False},
            "messages": [{"role": "user", "content": prompt + json.dumps(view, separators=(",", ":"))}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "decision", "schema": schema}}
            })
        usage = data["usage"]
        tokens = {k: usage[k] for k in ("prompt_tokens", "completion_tokens")}
        if any(type(n) is not int or n < 0 for n in tokens.values()):
            raise ValueError("missing measured usage")
        try:
            answer = json.loads(data["choices"][0]["message"]["content"])
            if set(answer) != set(fields) or any(type(answer[k]) not in (int, float)
                    or not math.isfinite(answer[k]) or not 0 <= answer[k] <= 1 for k in labels):
                raise ValueError("invalid predictions")
            if choices and answer["acquire"] not in fields["acquire"]["enum"]:
                raise ValueError("invalid source")
            if allow_abstention and type(answer["abstain"]) is not bool:
                raise ValueError("invalid abstention")
        except (ValueError, TypeError, KeyError):
            answer = None
        return answer, tokens


if __name__ == "__main__":
    import argparse
    import time
    from pathlib import Path
    import eval as pilot
    parser = argparse.ArgumentParser(description="24-case local endpoint smoke across pilot views")
    parser.add_argument("--port", type=int, default=18190)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--chat", action="store_true", help="replicate original chat smoke transport")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    endpoint = Inkling(args.port, native=not args.chat)
    finished = []
    if args.resume and args.out.exists():
        finished = [json.loads(line)["family"] for line in args.out.read_text().splitlines()]
        if finished != list(pilot.FAMILIES)[:len(finished)]:
            raise ValueError("unexpected smoke journal sequence")
    with args.out.open("a" if args.resume else "x", encoding="utf-8") as out:
        for family in pilot.FAMILIES:
            if family in finished:
                continue
            case = pilot.make_case("dev", family, 0, seed="24C-smoke")
            view = pilot.public_case(case)
            start = time.monotonic()
            answer, tokens = endpoint.predict({k: view[k] for k in ("task", "targets", "initial")}, view["targets"])
            row = dict(family=family, prediction=answer, targets=view["targets"], truth=case["truth"],
                       seconds=time.monotonic()-start, **tokens)
            print(json.dumps(row), file=out, flush=True)
