"""
Import smoke tests for installed package usage.
"""

import json
from importlib.resources import files


def test_import_smoke():
    import ogeth
    from ogeth import macro_params
    from ogeth.calibrate import Calibration

    assert ogeth is not None
    assert macro_params is not None
    assert Calibration is not None


def test_default_parameters_load():
    """
    The packaged calibration loads into the installed OG-Core without
    validation errors (it needs OG-Core features newer than some
    releases).
    """
    from ogcore.parameters import Specifications

    params = json.loads(
        files("ogeth")
        .joinpath("ogeth_default_parameters.json")
        .read_text(encoding="utf-8")
    )
    p = Specifications()
    p.update_specifications(params, raise_errors=True)
    assert p.start_year == params["start_year"]
