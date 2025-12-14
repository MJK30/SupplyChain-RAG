# derive_metrics.py
# Build weekly aggregates from your CSVs and emit RDF Observations (metrics_observations.ttl)
# - FIXED: URI slugging (no spaces) via slug()
# - FIXED: use Series.apply(...) instead of ndarray.map(...)
# - Helpful defaults + file existence checks

import argparse
import os
import sys
import re
from datetime import timedelta

import pandas as pd
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, XSD

BASE_IRI = "http://example.org/supply#"
NS = Namespace(BASE_IRI)


# -------------------------
# Helpers
# -------------------------

def slug(s: str) -> str:
    """
    Make a value safe for use in an IRI local part:
    - keep letters, digits, underscore
    - replace everything else with underscore
    """
    return re.sub(r'[^A-Za-z0-9_]+', '_', str(s).strip())


def iso_week_bounds(ts: pd.Timestamp):
    """
    Given a pandas Timestamp (naive or tz-aware), return:
      (week_id, week_start_date_str, week_end_date_str)
    - Week is Monday..Sunday based on the *local/naive* date given.
    - week_id is like '2025W37'
    """
    d = ts.to_pydatetime()
    start = d - timedelta(days=d.weekday())
    end = start + timedelta(days=6)
    # ISO week number from Monday-based start
    iso_year, iso_week, _ = start.isocalendar()
    week_id = f"{iso_year}W{iso_week:02d}"
    return week_id, start.date().isoformat(), end.date().isoformat()


def must_exist(path: str, label: str):
    if not os.path.exists(path):
        sys.exit(f"[ERROR] --{label} file not found at: {path}")


# -------------------------
# ETL
# -------------------------

def load_trade(trade_csv: str, tz: str | None) -> pd.DataFrame:
    """
    Return weekly aggregates by origin_country with:
      week_id, week_start, week_end, shipment_value_usd, shipment_weight_kg, shipments_count
    """
    df = pd.read_csv(trade_csv, parse_dates=["shipment_date"])
    # If you want timezone-aware bucketing, localize -> convert -> strip tz for 'analysis_date'
    if tz:
        # localize naive to tz, convert to UTC (storage), then convert back to analysis tz for bucketing
        df["shipment_date"] = (
            df["shipment_date"]
            .dt.tz_localize(tz, nonexistent="shift_forward", ambiguous="NaT")
            .dt.tz_convert("UTC")
        )
        df["analysis_date"] = df["shipment_date"].dt.tz_convert(tz).dt.tz_localize(None)
    else:
        df["analysis_date"] = df["shipment_date"]

    # Compute week fields
    week_triples = df["analysis_date"].apply(iso_week_bounds)
    df["week_id"] = week_triples.apply(lambda t: t[0])
    df["week_start"] = week_triples.apply(lambda t: t[1])
    df["week_end"] = week_triples.apply(lambda t: t[2])

    # Aggregate
    g = df.groupby(
        ["origin_country", "week_id", "week_start", "week_end"],
        as_index=False
    ).agg(
        shipment_value_usd=("declared_value_usd", "sum"),
        shipment_weight_kg=("net_weight_kg", "sum"),
        shipments_count=("shipment_id", "count"),
    )
    return g


def load_internal(internal_csv: str, tz: str | None) -> pd.DataFrame:
    """
    Return weekly aggregates by product_id with:
      week_id, week_start, week_end, production_units, deliveries_units, sales_orders_units
    """
    df = pd.read_csv(internal_csv, parse_dates=["date"])
    if tz:
        df["date"] = (
            df["date"]
            .dt.tz_localize(tz, nonexistent="shift_forward", ambiguous="NaT")
            .dt.tz_convert("UTC")
        )
        df["analysis_date"] = df["date"].dt.tz_convert(tz).dt.tz_localize(None)
    else:
        df["analysis_date"] = df["date"]

    week_triples = df["analysis_date"].apply(iso_week_bounds)
    df["week_id"] = week_triples.apply(lambda t: t[0])
    df["week_start"] = week_triples.apply(lambda t: t[1])
    df["week_end"] = week_triples.apply(lambda t: t[2])

    g = df.groupby(
        ["product_id", "week_id", "week_start", "week_end"],
        as_index=False
    ).agg(
        production_units=("production_units", "sum"),
        deliveries_units=("deliveries_units", "sum"),
        sales_orders_units=("sales_orders_units", "sum"),
    )
    return g


# -------------------------
# RDF writer
# -------------------------

def write_observations(
    out_ttl: str,
    wk_country: pd.DataFrame,
    wk_product: pd.DataFrame,
):
    g = Graph()
    # Optional: load your ontology_v2 if present (not required to serialize observations)
    for candidate in ("ontology_v2.ttl", "ontology_level2.ttl", "ontology.ttl"):
        if os.path.exists(candidate):
            try:
                g.parse(candidate, format="turtle")
                print(f"[info] loaded ontology: {candidate}")
                break
            except Exception as e:
                print(f"[warn] could not parse {candidate}: {e}")

    # Metric IRIs (must match what you've defined in your TTLs)
    iri_ShipmentValueUSD = URIRef(BASE_IRI + "ShipmentValueUSD")
    iri_ShipmentWeightKG = URIRef(BASE_IRI + "ShipmentWeightKG")
    iri_ShipmentsCount   = URIRef(BASE_IRI + "ShipmentsCount")

    iri_ProductionUnits  = URIRef(BASE_IRI + "ProductionUnits")
    iri_DeliveriesUnits  = URIRef(BASE_IRI + "DeliveriesUnits")
    iri_SalesOrdersUnits = URIRef(BASE_IRI + "SalesOrdersUnits")

    # --- Trade (by origin country) ---
    for _, row in wk_country.iterrows():
        country_id = slug(row["origin_country"])
        week_id = row["week_id"]
        week_start = row["week_start"]
        week_end = row["week_end"]

        country_uri = URIRef(BASE_IRI + country_id)

        # ShipmentValueUSD
        obs_val = URIRef(f"{BASE_IRI}Obs_Country_{country_id}_{week_id}_ValueUSD")
        g.add((obs_val, RDF.type, NS.Observation))
        g.add((obs_val, NS.observedFor, country_uri))
        g.add((obs_val, NS.hasMetric, iri_ShipmentValueUSD))
        g.add((obs_val, NS.periodStart, Literal(week_start, datatype=XSD.date)))
        g.add((obs_val, NS.periodEnd,   Literal(week_end,   datatype=XSD.date)))
        g.add((obs_val, NS.value, Literal(round(float(row["shipment_value_usd"]), 2), datatype=XSD.decimal)))
        g.add((obs_val, NS.unit,  Literal("USD")))

        # ShipmentWeightKG (optional but included)
        obs_w = URIRef(f"{BASE_IRI}Obs_Country_{country_id}_{week_id}_WeightKG")
        g.add((obs_w, RDF.type, NS.Observation))
        g.add((obs_w, NS.observedFor, country_uri))
        g.add((obs_w, NS.hasMetric, iri_ShipmentWeightKG))
        g.add((obs_w, NS.periodStart, Literal(week_start, datatype=XSD.date)))
        g.add((obs_w, NS.periodEnd,   Literal(week_end,   datatype=XSD.date)))
        g.add((obs_w, NS.value, Literal(round(float(row["shipment_weight_kg"]), 2), datatype=XSD.decimal)))
        g.add((obs_w, NS.unit,  Literal("kg")))

        # ShipmentsCount
        obs_c = URIRef(f"{BASE_IRI}Obs_Country_{country_id}_{week_id}_Count")
        g.add((obs_c, RDF.type, NS.Observation))
        g.add((obs_c, NS.observedFor, country_uri))
        g.add((obs_c, NS.hasMetric, iri_ShipmentsCount))
        g.add((obs_c, NS.periodStart, Literal(week_start, datatype=XSD.date)))
        g.add((obs_c, NS.periodEnd,   Literal(week_end,   datatype=XSD.date)))
        g.add((obs_c, NS.value, Literal(int(row["shipments_count"]), datatype=XSD.decimal)))
        g.add((obs_c, NS.unit,  Literal("count")))

    # --- Internal (by product) ---
    for _, row in wk_product.iterrows():
        product_id = slug(row["product_id"])
        week_id = row["week_id"]
        week_start = row["week_start"]
        week_end = row["week_end"]

        product_uri = URIRef(BASE_IRI + product_id)

        # Production
        obs_p = URIRef(f"{BASE_IRI}Obs_Product_{product_id}_{week_id}_Production")
        g.add((obs_p, RDF.type, NS.Observation))
        g.add((obs_p, NS.observedFor, product_uri))
        g.add((obs_p, NS.hasMetric, iri_ProductionUnits))
        g.add((obs_p, NS.periodStart, Literal(week_start, datatype=XSD.date)))
        g.add((obs_p, NS.periodEnd,   Literal(week_end,   datatype=XSD.date)))
        g.add((obs_p, NS.value, Literal(int(row["production_units"]), datatype=XSD.decimal)))
        g.add((obs_p, NS.unit,  Literal("units")))

        # Deliveries
        obs_d = URIRef(f"{BASE_IRI}Obs_Product_{product_id}_{week_id}_Deliveries")
        g.add((obs_d, RDF.type, NS.Observation))
        g.add((obs_d, NS.observedFor, product_uri))
        g.add((obs_d, NS.hasMetric, iri_DeliveriesUnits))
        g.add((obs_d, NS.periodStart, Literal(week_start, datatype=XSD.date)))
        g.add((obs_d, NS.periodEnd,   Literal(week_end,   datatype=XSD.date)))
        g.add((obs_d, NS.value, Literal(int(row["deliveries_units"]), datatype=XSD.decimal)))
        g.add((obs_d, NS.unit,  Literal("units")))

        # Sales Orders
        obs_s = URIRef(f"{BASE_IRI}Obs_Product_{product_id}_{week_id}_SalesOrders")
        g.add((obs_s, RDF.type, NS.Observation))
        g.add((obs_s, NS.observedFor, product_uri))
        g.add((obs_s, NS.hasMetric, iri_SalesOrdersUnits))
        g.add((obs_s, NS.periodStart, Literal(week_start, datatype=XSD.date)))
        g.add((obs_s, NS.periodEnd,   Literal(week_end,   datatype=XSD.date)))
        g.add((obs_s, NS.value, Literal(int(row["sales_orders_units"]), datatype=XSD.decimal)))
        g.add((obs_s, NS.unit,  Literal("units")))

    g.serialize(out_ttl, format="turtle")
    print(f"[ok] wrote {out_ttl} with {len(g)} triples")


# -------------------------
# CLI
# -------------------------

def main():
    ap = argparse.ArgumentParser(description="Derive weekly metrics and write RDF observations.")
    ap.add_argument("--internal", default="internal_supplygraph_like.csv",
                    help="Path to internal_supplygraph_like.csv (default: ./internal_supplygraph_like.csv)")
    ap.add_argument("--trade", default="trade_shipments_like.csv",
                    help="Path to trade_shipments_like.csv (default: ./trade_shipments_like.csv)")
    ap.add_argument("--out", default="metrics_observations.ttl",
                    help="Output TTL file (default: metrics_observations.ttl)")
    ap.add_argument("--tz", default=None,
                    help="Analysis timezone for week bucketing (e.g., Europe/Berlin). If omitted, treat dates as naive.")
    args = ap.parse_args()

    must_exist(args.internal, "internal")
    must_exist(args.trade, "trade")

    # Build aggregates
    wk_country = load_trade(args.trade, args.tz)
    wk_product = load_internal(args.internal, args.tz)

    # Write helper CSVs (optional for debugging)
    wk_country.to_csv("wk_country_shipment_value.csv", index=False)
    wk_product.to_csv("wk_product_internal.csv", index=False)
    print("[info] wrote wk_country_shipment_value.csv and wk_product_internal.csv")

    # Emit RDF
    write_observations(args.out, wk_country, wk_product)


if __name__ == "__main__":
    main()
    print("done")
