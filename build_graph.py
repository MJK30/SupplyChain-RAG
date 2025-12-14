from rdflib import Graph, ConjunctiveGraph, Namespace, Literal, RDF, URIRef
from rdflib.namespace import XSD, RDFS
import csv, re


BASE = "http://SupplyAgent.org/supply#"
NS = Namespace(BASE)

def create_URI(label):
    return URIRef(BASE + re.sub(r'[^A-Za-z0-9_]+','_', label.strip()))


def load_internal(g: ConjunctiveGraph, csv_path: str):
    ng = Graph(store=g.store, identifier=URIRef(BASE + "graph/internal"))
    
    with open(csv_path, newline='', encoding='utf-8') as f:
        rdr = csv.DictReader(f)
        for row in rdr:
            # Product
            p = create_URI(row["product_id"])
            ng.add((p, RDF.type, NS.Product))
            ng.add((p, NS.productId, Literal(row["product_id"])))
            ng.add((p, NS.productGroup, Literal(row["product_group"])))
            ng.add((p, NS.productSubgroup, Literal(row["product_subgroup"])))

            # Plant
            plant = create_URI(row["plant"])
            ng.add((plant, RDF.type, NS.Plant))

            # Storage
            storage = create_URI(row["storage"])
            ng.add((storage, RDF.type, NS.Storage))

            # Edges
            ng.add((p, NS.manufacturedAt, plant))
            ng.add((p, NS.storedAt, storage))
            
def load_trade(g: ConjunctiveGraph, csv_path: str):
    ng = Graph(store=g.store, identifier=URIRef(BASE+"graph/trade"))
    
    with open(csv_path, newline='', encoding='utf-8') as f:
        rdr = csv.DictReader(f)
        for row in rdr:
            sh = create_URI(row["shipment_id"])
            ng.add((sh, RDF.type, NS.Shipment))
            ng.add((sh, NS.shipmentId, Literal(row["shipment_id"])))
            ng.add((sh, NS.shipmentDate, Literal(row["shipment_date"], datatype=XSD.date)))
            ng.add((sh, NS.mode, Literal(row["mode"])))
            ng.add((sh, NS.incoterm, Literal(row["incoterm"])))
            ng.add((sh, NS.netWeightKg, Literal(row["net_weight_kg"], datatype=XSD.decimal)))
            ng.add((sh, NS.declaredValueUsd, Literal(row["declared_value_usd"], datatype=XSD.decimal)))
            ng.add((sh, NS.units, Literal(row["units"], datatype=XSD.integer)))
            ng.add((sh, NS.productKeywords, Literal(row["product_keywords"])))

            # Companies
            shipper = create_URI(row["shipper_company"])
            consig  = create_URI(row["consignee_company"])
            ng.add((shipper, RDF.type, NS.Company))
            ng.add((consig, RDF.type, NS.Company))
            ng.add((sh, NS.shipper, shipper))
            ng.add((sh, NS.consignee, consig))

            # Countries
            oc = create_URI(row["origin_country"])
            dc = create_URI(row["dest_country"])
            ng.add((oc, RDF.type, NS.Country))
            ng.add((dc, RDF.type, NS.Country))
            ng.add((sh, NS.originCountry, oc))
            ng.add((sh, NS.destCountry, dc))

            # Ports
            op = create_URI(row["origin_port"])
            dp = create_URI(row["dest_port"])
            ng.add((op, RDF.type, NS.Port))
            ng.add((dp, RDF.type, NS.Port))
            ng.add((sh, NS.originPort, op))
            ng.add((sh, NS.destPort, dp))

            # Port -> Country location links (helps reasoning)
            ng.add((op, NS.locatedIn, oc))
            ng.add((dp, NS.locatedIn, dc))

            # Commodity from HS6
            hs6 = row["hs6"]
            comm = create_URI(f"HS6_{hs6}")
            ng.add((comm, RDF.type, NS.Commodity))
            ng.add((comm, NS.hs6, Literal(hs6)))
            ng.add((sh, NS.carries, comm))
    


def main(): 
    
    g = ConjunctiveGraph()
    g.parse("ontology.ttl", format="turtle")
    load_internal(g, "internal_supplygraph_like.csv")
    load_trade(g, "trade_shipments_like.csv")
    g.serialize("level1_supply_kg.ttl", format="turtle")
    print("Turtle file created")


if __name__ == "__main__":
    main()