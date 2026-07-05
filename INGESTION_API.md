# Wastewater Live Monitor — Ingestion API Guide

This document explains how to push live sensor readings from your monitoring
system into our dashboard. It's written for engineers integrating an external
data source (no prior familiarity with our codebase assumed).

## Overview

There are three facilities you can push data to, identified by a short id:

| Facility id | Meaning |
|---|---|
| `etp` | Effluent Treatment Plant |
| `stp` | Sewage Treatment Plant |
| `wtp` | Water Treatment Plant |

The facility id is case-insensitive (`ETP`, `Etp`, `etp` all work — we lowercase
it internally). Any other value will be rejected with a `400` error.

You can push a reading at any time, at whatever cadence your system naturally
produces data — there is no fixed interval requirement and no need to send
every field every time.

## Authentication

None. This endpoint is intentionally open — just POST to the URL below with
no special header. This is a deliberate simplicity tradeoff for a low-stakes
testbed; if this ever needs to move toward production use with untrusted
networks, add a shared-secret or IP allowlist before relying on it.

## Endpoint: Push a reading

```
POST /ingest/<facility_id>
Headers:
  Content-Type: application/json
```

### Body fields

Send a JSON object containing **any subset** of the following fields. You do
not need to send all of them on every request — only send what you have.

| Field name | Unit | Type | Required | Description |
|---|---|---|---|---|
| `bod` | mg/L | number | No | Biochemical Oxygen Demand |
| `cod` | mg/L | number | No | Chemical Oxygen Demand |
| `tss` | mg/L | number | No | Total Suspended Solids |
| `tds` | mg/L | number | No | Total Dissolved Solids |
| `ph` | pH (0–14 scale) | number | No | pH value |
| `oil_grease` | mg/L | number | No | Oil & Grease |
| `ammonia` | mg/L | number | No | Ammonia |
| `conductivity` | µS/cm | number | No | Electrical conductivity |
| `temperature` | °C | number | No | Sample temperature |
| `flow_rate_kld` | KLD (kilolitres/day) | number | No | Flow rate through the plant |

At least **one** field must be present, or the request will be rejected.

Every value must be numeric (integers or decimals both fine). A malformed
value (e.g. a string that isn't a number) will cause the whole request to be
rejected with a `400` error — nothing partial gets saved.

### Example request

```bash
curl -X POST https://<our-backend-host>/ingest/etp \
  -H "Content-Type: application/json" \
  -d '{
    "bod": 45.2,
    "cod": 210,
    "tss": 88,
    "tds": 1900,
    "ph": 7.1,
    "oil_grease": 8.5,
    "ammonia": 12,
    "conductivity": 1400,
    "temperature": 28.5,
    "flow_rate_kld": 320
  }'
```

### Response codes

| Code | Meaning |
|---|---|
| `201 Created` | Reading accepted and stored |
| `400 Bad Request` | Invalid facility id, missing body, no recognized fields, or a non-numeric value |
| `500 Internal Server Error` | Unexpected server-side failure (rare — please report if you see this) |

### Example success response

```json
{
  "status": "ok",
  "facility_id": "etp",
  "reading": {
    "bod": 45.2,
    "cod": 210.0,
    "tss": 88.0,
    "tds": 1900.0,
    "ph": 7.1,
    "oil_grease": 8.5,
    "ammonia": 12.0,
    "conductivity": 1400.0,
    "temperature": 28.5,
    "flow_rate_kld": 320.0,
    "timestamp": "2026-07-05T09:15:00.123456+00:00"
  }
}
```

We add a `timestamp` (UTC, ISO-8601) automatically — you don't need to send one.

## Machine-readable schema

If you'd rather have your integration read the field list programmatically
instead of parsing this document, call:

```
GET /ingest/schema
```

This returns a JSON description of every accepted field (name, unit, type,
whether it's required — currently none are required individually, but at
least one must be present) and the endpoint path. Use this to keep your
integration in sync if we ever add new fields.

## Questions / issues

If you get consistent `400`s, check that your field names match exactly
(lowercase, underscores as shown above — e.g. `oil_grease`, not `oil&grease`
or `oilGrease`) and that all values are numbers, not strings.
