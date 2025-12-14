from rdflib import Graph

def run_query(g, path):
    with open(path, "r", encoding="utf-8") as f:
        q = f.read()
    return list(g.query(q))

def main():
    g = Graph()
    g.parse("ontology.ttl", format="turtle")
    g.parse("ontology_v2.ttl", format="turtle")
    g.parse("level1_enriched.ttl", format="turtle")   # requires Level 1 next-step construct
    g.parse("metrics_observations.ttl", format="turtle")

    print(f"Loaded {len(g)} triples.")

    print("\n== Country weekly shipment values ==")
    rows = run_query(g, "queries/E_country_declines.rq")
    for r in rows[:15]:
        print(tuple(r))

    print("\n== Product exposure by origin country (from enriched links) ==")
    rows = run_query(g, "queries/F_products_at_risk_from_country.rq")
    for r in rows[:15]:
        print(tuple(r))

if __name__ == "__main__":
    main()