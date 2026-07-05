from config.thresholds import check_parameter_violations, WASTEWATER_THRESHOLDS


def test_no_violations_for_normal_sample():
    sample = {
        "bod": 20, "cod": 100, "tss": 50, "tds": 1000,
        "ph": 7.0, "oil_grease": 5, "ammonia": 10,
        "conductivity": 1000, "temperature": 25,
    }
    violations = check_parameter_violations(sample)
    assert violations == []


def test_bod_critical_violation():
    violations = check_parameter_violations({"bod": 600})
    assert len(violations) == 1
    assert violations[0]["severity"] == "critical"
    assert violations[0]["parameter"] == "BOD (mg/L)"


def test_bod_warning_violation():
    violations = check_parameter_violations({"bod": 150})
    assert len(violations) == 1
    assert violations[0]["severity"] == "warning"


def test_ph_critical_low_and_high():
    low = check_parameter_violations({"ph": 3.0})
    high = check_parameter_violations({"ph": 12.0})
    assert low[0]["severity"] == "critical"
    assert high[0]["severity"] == "critical"


def test_conductivity_threshold_present_and_flagged():
    # Conductivity threshold is a new, proposed-not-verified addition.
    assert "Conductivity (µS/cm)" in WASTEWATER_THRESHOLDS
    violations = check_parameter_violations({"conductivity": 3500})
    assert violations[0]["severity"] == "critical"
    assert violations[0]["parameter"] == "Conductivity (µS/cm)"


def test_flow_rate_no_capacity_skipped():
    violations = check_parameter_violations({"flow_rate_kld": 1000})
    assert violations == []


def test_flow_rate_warning_above_90_percent_capacity():
    violations = check_parameter_violations({"flow_rate_kld": 460}, capacity_kld=500)
    assert len(violations) == 1
    assert violations[0]["severity"] == "warning"
    assert violations[0]["parameter"] == "Flow Rate (KLD)"


def test_flow_rate_critical_above_capacity():
    violations = check_parameter_violations({"flow_rate_kld": 600}, capacity_kld=500)
    assert violations[0]["severity"] == "critical"


def test_flow_rate_below_90_percent_no_violation():
    violations = check_parameter_violations({"flow_rate_kld": 300}, capacity_kld=500)
    assert violations == []


def test_non_numeric_value_ignored():
    violations = check_parameter_violations({"bod": "not-a-number"})
    assert violations == []


def test_none_value_ignored():
    violations = check_parameter_violations({"bod": None})
    assert violations == []


def test_multiple_violations_returned():
    sample = {"bod": 600, "cod": 1200, "ph": 3.0}
    violations = check_parameter_violations(sample)
    assert len(violations) == 3
