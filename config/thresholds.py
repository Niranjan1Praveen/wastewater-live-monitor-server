# config/thresholds.py
"""
Centralized thresholds for the wastewater live monitor backend.

The 8 core wastewater parameter thresholds below (BOD, COD, TSS, TDS, pH,
Oil & Grease, Ammonia, Temperature) are copied verbatim from the existing,
verified `server/config/thresholds.py` (CPCB / EPA based limits).

Two NEW thresholds are added for this project (Conductivity, Flow Rate).
These are PROPOSED, NOT EXTERNALLY VERIFIED — confirm with mentor/CPCB
before trusting them in real analysis. They are clearly flagged below.
"""

WASTEWATER_THRESHOLDS = {
    'BOD (mg/L)': {
        'critical': 500.0,
        'warning': 100.0,
        'normal': 30.0
    },
    'COD (mg/L)': {
        'critical': 1000.0,
        'warning': 500.0,
        'normal': 250.0
    },
    'TSS (mg/L)': {
        'critical': 300.0,
        'warning': 150.0,
        'normal': 100.0
    },
    'TDS (mg/L)': {
        'critical': 5000.0,
        'warning': 3000.0,
        'normal': 2100.0
    },
    'pH': {
        'critical_low': 5.5,
        'critical_high': 9.5,
        'warning_low': 6.0,
        'warning_high': 9.0,
        'normal_low': 6.5,
        'normal_high': 8.5
    },
    'Oil & Grease (mg/L)': {
        'critical': 50.0,
        'warning': 20.0,
        'normal': 10.0
    },
    'Ammonia (mg/L)': {
        'critical': 100.0,
        'warning': 50.0,
        'normal': 25.0
    },
    'Temperature (°C)': {
        'critical': 45.0,
        'warning': 35.0,
        'normal': 30.0
    },

    # --- PROPOSED, NOT EXTERNALLY VERIFIED --- confirm with mentor/CPCB ---
    'Conductivity (µS/cm)': {
        'critical': 3000.0,
        'warning': 2000.0,
        'normal': 1500.0
    },
    # Flow Rate has no fixed value on its own — it's checked as capacity-relative
    # in check_parameter_violations() below (see 'Flow Rate (KLD)' handling).
    # -----------------------------------------------------------------------
}

# Maps the incoming JSON field names (as posted to /ingest/<id> and /analyze/<id>)
# to the threshold dictionary keys above.
FIELD_TO_THRESHOLD_KEY = {
    'bod': 'BOD (mg/L)',
    'cod': 'COD (mg/L)',
    'tss': 'TSS (mg/L)',
    'tds': 'TDS (mg/L)',
    'ph': 'pH',
    'oil_grease': 'Oil & Grease (mg/L)',
    'ammonia': 'Ammonia (mg/L)',
    'conductivity': 'Conductivity (µS/cm)',
    'temperature': 'Temperature (°C)',
    # flow_rate_kld is handled separately (capacity-relative), not via
    # FIELD_TO_THRESHOLD_KEY / WASTEWATER_THRESHOLDS.
}


def check_parameter_violations(sample: dict, capacity_kld: float = None) -> list:
    """
    Check sample parameters against centralized thresholds.

    `sample` keys are the short field names used by the ingestion API
    (bod, cod, tss, tds, ph, oil_grease, ammonia, conductivity, temperature,
    flow_rate_kld) — NOT the verbose threshold-dict keys.

    `capacity_kld` is the facility's registered hydraulic capacity, used only
    for the flow_rate_kld capacity-relative check (PROPOSED logic, see above).
    Flow rate is skipped silently if capacity is not provided/registered.

    Returns a list of violation dicts: {parameter, value, severity, message}.
    """
    violations = []

    for field, threshold_key in FIELD_TO_THRESHOLD_KEY.items():
        if field not in sample or sample[field] is None:
            continue

        try:
            val_float = float(sample[field])
        except (ValueError, TypeError):
            continue

        limits = WASTEWATER_THRESHOLDS[threshold_key]

        if threshold_key == 'pH':
            if val_float <= limits.get('critical_low', 0.0) or val_float >= limits.get('critical_high', 14.0):
                violations.append({
                    'parameter': threshold_key,
                    'value': val_float,
                    'severity': 'critical',
                    'message': f"pH is {val_float} - outside critical safety limits ({limits.get('critical_low')}-{limits.get('critical_high')})"
                })
            elif val_float <= limits.get('warning_low', 0.0) or val_float >= limits.get('warning_high', 14.0):
                violations.append({
                    'parameter': threshold_key,
                    'value': val_float,
                    'severity': 'warning',
                    'message': f"pH is {val_float} - approaching limits; monitor closely"
                })
        else:
            critical = limits.get('critical', float('inf'))
            warning = limits.get('warning', float('inf'))

            if val_float >= critical:
                violations.append({
                    'parameter': threshold_key,
                    'value': val_float,
                    'severity': 'critical',
                    'message': f"{threshold_key} is {val_float} - exceeds critical limit ({critical})"
                })
            elif val_float >= warning:
                violations.append({
                    'parameter': threshold_key,
                    'value': val_float,
                    'severity': 'warning',
                    'message': f"{threshold_key} is {val_float} - exceeds warning limit ({warning})"
                })

    # --- Flow rate: PROPOSED capacity-relative logic, not externally verified ---
    flow_rate = sample.get('flow_rate_kld')
    if flow_rate is not None and capacity_kld:
        try:
            flow_val = float(flow_rate)
            cap_val = float(capacity_kld)
            if cap_val > 0:
                if flow_val > cap_val:
                    violations.append({
                        'parameter': 'Flow Rate (KLD)',
                        'value': flow_val,
                        'severity': 'critical',
                        'message': f"Flow rate is {flow_val} KLD - exceeds registered capacity ({cap_val} KLD); hydraulic overload"
                    })
                elif flow_val > 0.9 * cap_val:
                    violations.append({
                        'parameter': 'Flow Rate (KLD)',
                        'value': flow_val,
                        'severity': 'warning',
                        'message': f"Flow rate is {flow_val} KLD - above 90% of registered capacity ({cap_val} KLD)"
                    })
        except (ValueError, TypeError):
            pass

    return violations
