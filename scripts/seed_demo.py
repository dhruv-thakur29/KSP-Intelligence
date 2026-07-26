"""
Seed the database with realistic demo data for local/demo use.

Goes entirely through the service layer (`app/services/*.py`), the same
layer the API routes call — never touches repositories or the ORM
directly — so the same business-rule validation (duplicate checks, FK
existence, etc.) that protects a real request also protects this
script.

Idempotent: if `district` already has rows, the script exits without
writing anything, so it's safe to run against a database that's already
been seeded (e.g. accidentally re-running it in a demo environment).

Usage (from the `backend/` directory, with the venv active and the
usual POSTGRES_* env vars / `.env` in place):

    python -m scripts.seed_demo
"""

import asyncio
from datetime import datetime, timedelta

from app.database.postgres import AsyncSessionLocal
from app.schemas.associations import (
    FIRAccusedCreate,
    FIRCategoryCreate,
    FIRVictimCreate,
    InvestigationAssignmentCreate,
)
from app.schemas.case import CrimeRecordCreate, CrimeTimelineEventCreate, EvidenceCreate
from app.schemas.fir import FIRCreate
from app.schemas.person import (
    CriminalDetailCreate,
    OfficerDetailCreate,
    PersonCreate,
    VictimDetailCreate,
)
from app.schemas.reference import CrimeCategoryCreate, DistrictCreate, PoliceStationCreate
from app.services.association_service import (
    FIRAccusedService,
    FIRCategoryService,
    FIRVictimService,
    InvestigationAssignmentService,
)
from app.services.case_service import (
    CrimeRecordService,
    CrimeTimelineEventService,
    EvidenceService,
)
from app.services.fir_service import FIRService
from app.services.person_service import (
    CriminalDetailService,
    OfficerDetailService,
    PersonService,
    VictimDetailService,
)
from app.services.reference_service import (
    CrimeCategoryService,
    DistrictService,
    PoliceStationService,
)


async def seed(session) -> None:
    districts = DistrictService(session)
    stations = PoliceStationService(session)
    categories = CrimeCategoryService(session)
    persons = PersonService(session)
    officers = OfficerDetailService(session)
    criminals = CriminalDetailService(session)
    victims = VictimDetailService(session)
    firs = FIRService(session)
    cases = CrimeRecordService(session)
    timeline = CrimeTimelineEventService(session)
    evidence = EvidenceService(session)
    fir_accused = FIRAccusedService(session)
    fir_victims = FIRVictimService(session)
    fir_categories = FIRCategoryService(session)
    assignments = InvestigationAssignmentService(session)

    # -- Districts & stations -------------------------------------------------
    d_blr = await districts.create_district(
        DistrictCreate(name="Bengaluru Urban", code="BLR", state="Karnataka")
    )
    d_mys = await districts.create_district(
        DistrictCreate(name="Mysuru", code="MYS", state="Karnataka")
    )

    s_mgroad = await stations.create_police_station(
        PoliceStationCreate(
            district_id=d_blr.id,
            name="MG Road Police Station",
            jurisdiction_area="MG Road, Bengaluru",
            contact_number="080-25580100",
        )
    )
    s_indiranagar = await stations.create_police_station(
        PoliceStationCreate(
            district_id=d_blr.id,
            name="Indiranagar Police Station",
            jurisdiction_area="Indiranagar, Bengaluru",
            contact_number="080-25580200",
        )
    )
    s_mysuru_east = await stations.create_police_station(
        PoliceStationCreate(
            district_id=d_mys.id,
            name="Mysuru East Police Station",
            jurisdiction_area="Vontikoppal, Mysuru",
            contact_number="0821-2520100",
        )
    )

    # -- Crime categories -------------------------------------------------------
    cat_theft = await categories.create_crime_category(
        CrimeCategoryCreate(code="IPC379", name="Theft", severity="moderate")
    )
    cat_murder = await categories.create_crime_category(
        CrimeCategoryCreate(code="IPC302", name="Murder", severity="critical")
    )
    cat_assault = await categories.create_crime_category(
        CrimeCategoryCreate(code="IPC323", name="Voluntarily Causing Hurt", severity="minor")
    )
    cat_cyber = await categories.create_crime_category(
        CrimeCategoryCreate(code="IT66C", name="Identity Theft (Cyber)", severity="severe")
    )

    # -- Persons + role subtypes -------------------------------------------------

    async def make_officer(name, gender, badge, rank, station_id):
        p = await persons.create_person(PersonCreate(full_name=name, gender=gender))
        await officers.create_officer_detail(
            p.id, OfficerDetailCreate(badge_number=badge, rank=rank, station_id=station_id)
        )
        return p

    async def make_victim(name, gender, vulnerable=False):
        p = await persons.create_person(PersonCreate(full_name=name, gender=gender))
        await victims.create_victim_detail(
            p.id, VictimDetailCreate(vulnerability_flag=vulnerable)
        )
        return p

    async def make_criminal(name, gender, risk_level, alias=None):
        p = await persons.create_person(PersonCreate(full_name=name, gender=gender))
        await criminals.create_criminal_detail(
            p.id, CriminalDetailCreate(risk_level=risk_level, alias=alias)
        )
        return p

    officer_ramesh = await make_officer(
        "Ramesh Kumar", "male", "KA-001", "inspector", s_mgroad.id
    )
    officer_priya = await make_officer(
        "Priya Sharma", "female", "KA-002", "sub_inspector", s_mgroad.id
    )
    officer_arjun = await make_officer(
        "Arjun Rao", "male", "KA-101", "inspector", s_indiranagar.id
    )
    officer_lakshmi = await make_officer(
        "Lakshmi Naidu", "female", "KA-201", "sub_inspector", s_mysuru_east.id
    )

    victim_asha = await make_victim("Asha Devi", "female", vulnerable=True)
    victim_ravi = await make_victim("Ravi Shankar", "male")
    victim_meena = await make_victim("Meena Iyer", "female")

    accused_suresh = await make_criminal("Suresh Gowda", "male", "high", alias="Sury")
    accused_vikram = await make_criminal("Vikram Singh", "male", "medium")
    accused_anita = await make_criminal("Anita Bose", "female", "low")

    # -- FIRs, cases, and the case narrative ------------------------------------

    base_date = datetime(2026, 1, 5, 9, 30)

    async def build_case(
        fir_number, station_id, officer, complainant_statement,
        victim, accused, category, filed_at, event_specs, evidence_specs,
        lead_officer, close_case,
    ):
        fir = await firs.create_fir(
            FIRCreate(
                fir_number=fir_number,
                station_id=station_id,
                filed_by_officer_id=officer.id,
                complainant_statement=complainant_statement,
                date_filed=filed_at,
            )
        )
        await fir_victims.add_victim(
            FIRVictimCreate(fir_id=fir.id, person_id=victim.id, is_complainant=True)
        )
        await fir_accused.add_accused(
            FIRAccusedCreate(fir_id=fir.id, person_id=accused.id)
        )
        await fir_categories.add_category(
            FIRCategoryCreate(fir_id=fir.id, category_id=category.id, is_primary_category=True)
        )

        case = await cases.create_crime_record(
            CrimeRecordCreate(fir_id=fir.id, opened_date=filed_at)
        )

        for offset_hours, event_type, description in event_specs:
            await timeline.create_event(
                CrimeTimelineEventCreate(
                    case_id=case.id,
                    event_type=event_type,
                    description=description,
                    event_date=filed_at + timedelta(hours=offset_hours),
                    recorded_by_officer_id=officer.id,
                )
            )

        for ev_type, description, storage_ref in evidence_specs:
            await evidence.create_evidence(
                EvidenceCreate(
                    case_id=case.id,
                    type=ev_type,
                    description=description,
                    collected_by_officer_id=officer.id,
                    storage_reference=storage_ref,
                )
            )

        await assignments.assign_officer(
            InvestigationAssignmentCreate(
                case_id=case.id,
                officer_person_id=lead_officer.id,
                role="investigating_officer",
                assigned_date=filed_at,
            )
        )

        if close_case:
            await cases.close_case(case.id)

        return fir, case

    await build_case(
        fir_number="BLR/MGR/2026/0001",
        station_id=s_mgroad.id,
        officer=officer_ramesh,
        complainant_statement="Complainant reported a two-wheeler stolen from outside her residence overnight.",
        victim=victim_asha,
        accused=accused_suresh,
        category=cat_theft,
        filed_at=base_date,
        event_specs=[
            (0, "fir_registered", "FIR registered at MG Road PS."),
            (6, "evidence_collected", "CCTV footage from a nearby shop collected."),
            (72, "arrest_made", "Suresh Gowda apprehended near KR Market."),
        ],
        evidence_specs=[
            ("digital", "CCTV footage (48h, 2 cameras)", "EVID-BLR-0001-A"),
            ("physical", "Recovered two-wheeler, chassis matched to complaint", "EVID-BLR-0001-B"),
        ],
        lead_officer=officer_ramesh,
        close_case=True,
    )

    await build_case(
        fir_number="BLR/MGR/2026/0002",
        station_id=s_mgroad.id,
        officer=officer_priya,
        complainant_statement="Complainant alleges an unauthorized transaction after a phishing call impersonating bank support.",
        victim=victim_meena,
        accused=accused_vikram,
        category=cat_cyber,
        filed_at=base_date + timedelta(days=10),
        event_specs=[
            (0, "fir_registered", "FIR registered; cybercrime cell looped in."),
            (24, "evidence_collected", "Bank transaction logs and call records requested."),
        ],
        evidence_specs=[
            ("digital", "Bank transaction logs (3 months)", "EVID-BLR-0002-A"),
        ],
        lead_officer=officer_priya,
        close_case=False,
    )

    await build_case(
        fir_number="BLR/IND/2026/0003",
        station_id=s_indiranagar.id,
        officer=officer_arjun,
        complainant_statement="Complainant reports being assaulted outside a bar following a dispute over a parking spot.",
        victim=victim_ravi,
        accused=accused_anita,
        category=cat_assault,
        filed_at=base_date + timedelta(days=18),
        event_specs=[
            (0, "fir_registered", "FIR registered at Indiranagar PS."),
            (2, "hearing_held", "Initial statement recorded before magistrate."),
        ],
        evidence_specs=[
            ("testimonial", "Witness statement from bar staff", None),
        ],
        lead_officer=officer_arjun,
        close_case=False,
    )

    fir4, case4 = await build_case(
        fir_number="MYS/EST/2026/0004",
        station_id=s_mysuru_east.id,
        officer=officer_lakshmi,
        complainant_statement="Family reports a suspicious death; investigation opened as a serious crime.",
        victim=victim_asha,
        accused=accused_suresh,
        category=cat_murder,
        filed_at=base_date + timedelta(days=25),
        event_specs=[
            (0, "fir_registered", "FIR registered; forensic team dispatched."),
            (5, "evidence_collected", "Forensic samples collected from the scene."),
            (240, "chargesheet_filed", "Chargesheet filed before the sessions court."),
        ],
        evidence_specs=[
            ("physical", "Forensic samples (scene)", "EVID-MYS-0004-A"),
            ("digital", "Mobile tower dump for the area", "EVID-MYS-0004-B"),
        ],
        lead_officer=officer_lakshmi,
        close_case=False,
    )
    # A second officer assisting on the more serious case, to demonstrate
    # a multi-officer InvestigationAssignment on a single CrimeRecord.
    await assignments.assign_officer(
        InvestigationAssignmentCreate(
            case_id=case4.id,
            officer_person_id=officer_ramesh.id,
            role="assisting_officer",
        )
    )

    print("Seed complete:")
    print(f"  Districts: 2, Police stations: 3, Crime categories: 4")
    print(f"  Persons: 4 officers, 3 victims, 3 accused")
    print(f"  FIRs/CrimeRecords: 4 (1 closed)")


async def main() -> None:
    async with AsyncSessionLocal() as session:
        existing = await DistrictService(session).list_districts(limit=1)
        if existing:
            print("Database already has districts — skipping seed (idempotent no-op).")
            return
        await seed(session)
        await session.commit()


if __name__ == "__main__":
    asyncio.run(main())
