"""
Cypher query constants for the graph sync layer.

Every query here is a plain string constant — no business logic, no
Python control flow. Node-creation queries `MERGE` on the Postgres
primary key (passed as `$id`) so re-running a sync is idempotent: the
same Person/Station/FIR/Case always updates one node rather than
duplicating it. Relationship queries `MATCH` both endpoint nodes by
their `id` and `MERGE` the relationship between them, so a relationship
is only created once its endpoint nodes already exist — callers are
responsible for sequencing (see `app.neo4j.graph_service`).
"""

# --- Node creation ----------------------------------------------------

CREATE_PERSON = """
MERGE (p:Person {id: $id})
SET p.full_name = $full_name,
    p.gender = $gender,
    p.national_id_number = $national_id_number,
    p.photo_url = $photo_url
RETURN p
"""

CREATE_STATION = """
MERGE (s:PoliceStation {id: $id})
SET s.name = $name,
    s.jurisdiction_area = $jurisdiction_area,
    s.district_id = $district_id
RETURN s
"""

CREATE_FIR = """
MERGE (f:FIR {id: $id})
SET f.fir_number = $fir_number,
    f.date_filed = $date_filed,
    f.station_id = $station_id
RETURN f
"""

CREATE_CASE = """
MERGE (c:Case {id: $id})
SET c.status = $status,
    c.opened_date = $opened_date,
    c.closed_date = $closed_date,
    c.district_id = $district_id
RETURN c
"""

CREATE_CRIME_CATEGORY = """
MERGE (cc:CrimeCategory {id: $id})
SET cc.code = $code,
    cc.name = $name,
    cc.severity = $severity
RETURN cc
"""

# --- Relationship creation ----------------------------------------------

# (OfficerDetail person) -[:INVESTIGATES]-> (Case) — general officer/case
# link; ASSIGNED_TO (below) is the InvestigationAssignment-specific edge.
CREATE_INVESTIGATES = """
MATCH (o:Person {id: $officer_id})
MATCH (c:Case {id: $case_id})
MERGE (o)-[r:INVESTIGATES]->(c)
SET r.role = $role
RETURN r
"""

# (Person) -[:ACCUSED_IN]-> (FIR), mirrors FIRAccused.
CREATE_ACCUSED = """
MATCH (p:Person {id: $person_id})
MATCH (f:FIR {id: $fir_id})
MERGE (p)-[r:ACCUSED_IN]->(f)
SET r.arrest_status = $arrest_status
RETURN r
"""

# (Person) -[:VICTIM_OF]-> (FIR), mirrors FIRVictim.
CREATE_VICTIM = """
MATCH (p:Person {id: $person_id})
MATCH (f:FIR {id: $fir_id})
MERGE (p)-[r:VICTIM_OF]->(f)
SET r.is_complainant = $is_complainant
RETURN r
"""

# (FIR) -[:REGISTERED_AT]-> (PoliceStation), mirrors FIR.station_id.
CREATE_REGISTERED_AT = """
MATCH (f:FIR {id: $fir_id})
MATCH (s:PoliceStation {id: $station_id})
MERGE (f)-[r:REGISTERED_AT]->(s)
RETURN r
"""

# (Case) -[:BASED_ON]-> (FIR), mirrors CrimeRecord.fir_id.
CREATE_BASED_ON = """
MATCH (c:Case {id: $case_id})
MATCH (f:FIR {id: $fir_id})
MERGE (c)-[r:BASED_ON]->(f)
RETURN r
"""

# (OfficerDetail person) -[:ASSIGNED_TO]-> (Case), mirrors
# InvestigationAssignment.
CREATE_ASSIGNED_TO = """
MATCH (o:Person {id: $officer_id})
MATCH (c:Case {id: $case_id})
MERGE (o)-[r:ASSIGNED_TO]->(c)
SET r.role = $role,
    r.assigned_date = $assigned_date,
    r.relieved_date = $relieved_date
RETURN r
"""

# (Case) -[:HAS_CATEGORY]-> (CrimeCategory), mirrors FIRCategory via the
# case opened against that FIR — see `app.neo4j.sync.sync_fir_category`.
CREATE_HAS_CATEGORY = """
MATCH (c:Case {id: $case_id})
MATCH (cc:CrimeCategory {id: $category_id})
MERGE (c)-[r:HAS_CATEGORY]->(cc)
RETURN r
"""