import pytest
from spiral_ln.chs_service.memory_bench import benchmark, acceptance, run_case, MODES
from spiral_ln.chs_service.env import make_case, seed_for


def test_memory_contract():
    a = benchmark('dev', 4, 65536)
    b = benchmark('dev', 4, 65536)
    assert a == b
    assert a['episodes'] == 48
    acceptance(a)


@pytest.mark.parametrize('family', ['S03', 'S04', 'S07', 'S08'])
def test_same_observations_and_actions(family):
    case = make_case(family, seed_for('dev', 23), render_artifacts=True)
    results = [run_case(case, mode) for mode in MODES]
    assert all(r['query_schedule'] == results[0]['query_schedule'] for r in results)
    assert all(r['observed_bytes'] == results[0]['observed_bytes'] for r in results)
    assert results[0]['result']['accepted'] and results[1]['result']['accepted']
    if family in ('S07', 'S08'):
        assert not results[2]['result']['supported']
        assert not results[2]['result']['accepted']
