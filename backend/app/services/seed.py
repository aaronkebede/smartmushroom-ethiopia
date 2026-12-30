import math
import random
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import (
    Alert,
    AuditLog,
    BatchStageEvent,
    ContaminationRecord,
    EnvironmentalThreshold,
    Expense,
    HarvestRecord,
    ProductionBatch,
    ProductionUnit,
    Report,
    STAGE_NAMES,
    Sale,
    Sensor,
    SensorReading,
    SpentSubstrate,
    SubstrateBatch,
    SubstrateFormulation,
    SystemMeta,
    Training,
    User,
    WasteBaseline,
    WasteCollection,
    WasteSource,
)
from app.security import generate_device_api_key, hash_secret
from app.services.alerts import evaluate_reading_alerts
from app.services.analytics import (
    compute_environmental_indicators,
    compute_finance_summary,
    compute_yield_analytics,
)

DEMO_USERS = [
    ("admin", "admin@ecusta-smartmushroom.et", "Dr. Alemayehu Bekele", "Admin@2027", "admin", None),
    ("manager", "manager@ecusta-smartmushroom.et", "W/ro Tigist Haile", "Manager@2027", "project_manager", None),
    ("tech", "tech@ecusta-smartmushroom.et", "Ato Dawit Tadesse", "Tech@2027", "technical_officer", None),
    ("iot", "iot@ecusta-smartmushroom.et", "Eng. Hanna Girma", "IoT@2027", "iot_officer", None),
    ("leader_u1", "dorebafano@ecusta-smartmushroom.et", "W/ro Muluwork Tesfaye", "Leader@2027", "community_leader", "UNIT-HZ-01"),
    ("entry_u1", "entry1@ecusta-smartmushroom.et", "Ato Samuel Desta", "Entry@2027", "data_entry", "UNIT-HZ-01"),
    ("evaluator", "gef.evaluator@ecusta-smartmushroom.et", "GEF SGP Evaluator", "Eval@2027", "viewer", None),
]

DEMO_DEVICE_KEYS = {
    "ESP32-ECUSTA-01": "sme_demo_ecusta_room_01_key",
    "ESP32-ECUSTA-02": "sme_demo_ecusta_incu_02_key",
    "ESP32-DORE-01": "sme_demo_dore_room_01_key",
    "ESP32-TULA-01": "sme_demo_tula_room_01_key",
    "ESP32-TABOR-01": "sme_demo_tabor_room_01_key",
}


def seed_database(db: Session, force: bool = False) -> dict:
    if db.query(User).count() > 0 and not force:
        return {"seeded": False, "message": "Database already populated."}

    if force:
        # Clear operational tables cleanly in dependency order
        for tbl in [
            Alert, AuditLog, BatchStageEvent, ContaminationRecord, HarvestRecord,
            SpentSubstrate, Sale, Expense, SensorReading, ProductionBatch,
            WasteCollection, SubstrateBatch, SubstrateFormulation, WasteSource,
            WasteBaseline, Training, Report, EnvironmentalThreshold, Sensor,
            User, ProductionUnit, SystemMeta,
        ]:
            db.query(tbl).delete()
        db.commit()

    rng = random.Random(2027)
    now = datetime.now(timezone.utc)
    today = date.today()

    # 1. Production Units (1 Demo/Training Center + 3 Community Units)
    units_spec = [
        ("UNIT-DEMO-00", "ECUSTA-HLI Demo & Training Center", "demo_center", "Hawassa Campus, Sidama", "Hawassa City", 800, "Dr. Alemayehu Bekele", "Primary research, spawn preparation, and farmer training hub."),
        ("UNIT-HZ-01", "Hawassa Zuria Unit 1 – Dore Bafano", "community_unit", "Dore Bafano Kebele", "Hawassa Zuria", 500, "W/ro Muluwork Tesfaye", "Women-led community circular bioeconomy enterprise."),
        ("UNIT-HZ-02", "Hawassa Zuria Unit 2 – Tula", "community_unit", "Tula Sub-city Area", "Hawassa Zuria", 450, "W/ro Genet Abebe", "Youth & women cooperative mushroom house adjacent to coffee mill."),
        ("UNIT-HC-03", "Hawassa City Unit 3 – Tabor", "community_unit", "Tabor Sub-city, Hawassa", "Hawassa City", 400, "Ato Bereket Yohannes", "Peri-urban cooperative serving local restaurants and hotels."),
    ]
    unit_map: dict[str, ProductionUnit] = {}
    for code, name, utype, loc, district, cap, lead, notes in units_spec:
        u = ProductionUnit(
            code=code, name=name, unit_type=utype, location=loc,
            district=district, capacity_bags=cap, lead_contact_name=lead, status="active", notes=notes,
        )
        db.add(u)
        db.flush()
        unit_map[code] = u

    # 2. Users (all 7 RBAC roles)
    user_map: dict[str, User] = {}
    for username, email, full_name, pwd, role, ucode in DEMO_USERS:
        usr = User(
            username=username,
            email=email,
            full_name=full_name,
            password_hash=hash_secret(pwd),
            role=role,
            unit_id=unit_map[ucode].id if ucode else None,
            is_active=True,
        )
        db.add(usr)
        db.flush()
        user_map[username] = usr

    admin = user_map["admin"]
    tech = user_map["tech"]
    iot = user_map["iot"]
    leader_u1 = user_map["leader_u1"]

    # 3. Environmental Thresholds (stage- and strain-specific — NOT one universal range!)
    thresholds_spec = [
        ("Pleurotus ostreatus", "incubation", 20.0, 26.0, 60.0, 75.0, 2500.0, 22.0, 29.0, "Verify dark room cooling, passive airflow, and avoid overheating substrate core."),
        ("Pleurotus ostreatus", "pinning", 16.0, 22.0, 88.0, 95.0, 900.0, 17.0, 23.0, "Increase misting frequency and fresh-air exchange to trigger uniform pinhead formation."),
        ("Pleurotus ostreatus", "fruiting", 18.0, 24.0, 80.0, 92.0, 1000.0, 19.0, 25.0, "Check humidification, misting nozzles, ventilation flaps, and water reservoir availability."),
        ("Pleurotus ostreatus", "post_harvest", 15.0, 23.0, 65.0, 80.0, 1500.0, None, None, "Clean shelving, remove stubs, and maintain moderate humidity before next flush."),
        ("Pleurotus pulmonarius", "incubation", 22.0, 28.0, 60.0, 75.0, 2800.0, 23.0, 30.0, "Warm-adapted strain: maintain gentle ventilation to prevent substrate overheating above 30°C."),
        ("Pleurotus pulmonarius", "fruiting", 20.0, 27.0, 78.0, 90.0, 1100.0, 21.0, 28.0, "Check shade netting and evaporative misting during afternoon Sidama heat peaks."),
    ]
    for strain, stage, tmin, tmax, hmin, hmax, co2m, smin, smax, rec in thresholds_spec:
        db.add(EnvironmentalThreshold(
            strain_name=strain, production_stage=stage, unit_id=None,
            temp_min=tmin, temp_max=tmax, humidity_min=hmin, humidity_max=hmax,
            co2_max=co2m, substrate_temp_min=smin, substrate_temp_max=smax,
            recommended_action=rec, is_active=True, updated_by_id=admin.id,
        ))
    db.flush()

    # 4. Sensors (ESP32 fleet)
    import hashlib
    sensors_spec = [
        ("ESP32-ECUSTA-01", "Demo Center – Fruiting Room A", "UNIT-DEMO-00", "multi_sensor", "ESP32-WROOM-32 + SHT31 + DS18B20 + SCD41", True, False, True, "Fruiting Room A", True, 2),
        ("ESP32-ECUSTA-02", "Demo Center – Incubation Bay", "UNIT-DEMO-00", "multi_sensor", "ESP32-WROOM-32 + SHT31 + DS18B20", False, True, True, "Incubation Bay B", True, 3),
        ("ESP32-DORE-01", "Dore Bafano – Growing House", "UNIT-HZ-01", "multi_sensor", "ESP32-WROOM-32 + SHT31 + DS18B20", False, False, True, "Main Growing Room", True, 4),
        ("ESP32-TULA-01", "Tula Unit – Growing House", "UNIT-HZ-02", "room_env", "ESP32-WROOM-32 + SHT31", False, False, False, "Growing Room 1", True, 5),
        ("ESP32-TABOR-01", "Tabor Unit – Growing House", "UNIT-HC-03", "multi_sensor", "ESP32-WROOM-32 + SHT31 + DS18B20", False, False, True, "Growing Room 1", True, 48),  # 48 min ago => Offline demo!
    ]
    sensor_map: dict[str, Sensor] = {}
    for uid, name, ucode, stype, model, has_co2, has_light, has_sub, loc, active, seen_min_ago in sensors_spec:
        raw_key = DEMO_DEVICE_KEYS[uid]
        s = Sensor(
            device_uid=uid, name=name, unit_id=unit_map[ucode].id, sensor_type=stype,
            hardware_model=model, has_co2=has_co2, has_light=has_light, has_substrate_probe=has_sub,
            location_label=loc,
            api_key_hash=hashlib.sha256(raw_key.encode("utf-8")).hexdigest(),
            api_key_prefix=raw_key[:10],
            firmware_version="1.2.0",
            sampling_interval_sec=300,
            offline_threshold_min=15,
            is_active=active,
            last_seen_at=now - timedelta(minutes=seen_min_ago),
            last_buffered_sync_at=(now - timedelta(hours=3)) if uid == "ESP32-DORE-01" else None,
        )
        db.add(s)
        db.flush()
        sensor_map[uid] = s

    # 5. Waste Sources
    sources_spec = [
        ("WS-001", "Dore Bafano Coffee Washing Station", "coffee_washing_station", "Dore Bafano, Hawassa Zuria", "Coord-DB-01", "Seasonal wet/dry parchment & pulp supplier."),
        ("WS-002", "Tula Cooperative Coffee Huller", "coffee_huller", "Tula Sub-city, Hawassa", "Coord-TL-04", "Dry coffee husk available year-round."),
        ("WS-003", "Sidama Highlands Dry Mill #2", "cooperative_mill", "Hawassa Industrial Edge", "Coord-SH-02", "Primary parchment & husk partner."),
        ("WS-004", "Wondo-Dore Smallholder Maize Group", "maize_farm", "Hawassa Zuria", "Coord-MZ-03", "Post-harvest maize cob & stover residues."),
        ("WS-005", "Tabor Agro-Processing Cooperative", "other", "Tabor, Hawassa City", "Coord-TB-07", "Wheat bran supplement and enset residue partner."),
    ]
    source_map: dict[str, WasteSource] = {}
    for code, name, stype, loc, cref, notes in sources_spec:
        ws = WasteSource(code=code, name=name, source_type=stype, location=loc, contact_ref=cref, notes=notes)
        db.add(ws)
        db.flush()
        source_map[code] = ws

    # 6. Substrate Formulations (clearly marked illustrative per spec p.8!)
    form_spec = [
        (
            "FORM-A",
            "Coffee Husk Primary (70/20/10)",
            "Standard Sidama dry coffee husk base supplemented with maize residue and wheat bran/lime.",
            70.0, 20.0, 10.0, 0.0, 65.0, 100.0,
            [
                {"ingredient": "Coffee husk (dry, chopped)", "qty_kg": 70, "pct": 70, "category": "coffee_waste"},
                {"ingredient": "Maize residue (stover/cobs)", "qty_kg": 20, "pct": 20, "category": "other_residue"},
                {"ingredient": "Supplementary material (wheat bran + 1% CaCO3)", "qty_kg": 10, "pct": 10, "category": "supplement"},
            ],
            "Matches illustrative example formulation in project specification. Actual optimum confirmed in pilot trials.",
        ),
        (
            "FORM-B",
            "Parchment & Husk Blend (50/30/15/5)",
            "Balanced parchment and husk blend offering improved aeration and moisture retention.",
            80.0, 15.0, 5.0, 0.0, 66.0, 100.0,
            [
                {"ingredient": "Coffee parchment", "qty_kg": 50, "pct": 50, "category": "coffee_waste"},
                {"ingredient": "Coffee husk", "qty_kg": 30, "pct": 30, "category": "coffee_waste"},
                {"ingredient": "Maize residue", "qty_kg": 15, "pct": 15, "category": "other_residue"},
                {"ingredient": "Wheat bran + agricultural lime", "qty_kg": 5, "pct": 5, "category": "supplement"},
            ],
            "Designed for higher porosity and lower waterlogging risk during fruiting.",
        ),
        (
            "FORM-C",
            "Coffee Pulp + Enset Fiber (55/30/15)",
            "Sun-dried coffee pulp paired with local enset/maize fiber residues for rapid mycelial run.",
            55.0, 15.0, 15.0, 15.0, 64.0, 100.0,
            [
                {"ingredient": "Sun-dried coffee pulp", "qty_kg": 55, "pct": 55, "category": "coffee_waste"},
                {"ingredient": "Maize residue", "qty_kg": 15, "pct": 15, "category": "other_residue"},
                {"ingredient": "Enset leaf/fiber residue", "qty_kg": 15, "pct": 15, "category": "other_residue"},
                {"ingredient": "Wheat bran & gypsum supplement", "qty_kg": 15, "pct": 15, "category": "supplement"},
            ],
            "Requires thorough drying and pasteurization because pulp has higher initial sugar/moisture.",
        ),
    ]
    form_map: dict[str, SubstrateFormulation] = {}
    for code, name, desc, cp, mp, sp, op, moist, ref_kg, ing, notes in form_spec:
        f = SubstrateFormulation(
            code=code, name=name, description=desc,
            coffee_waste_pct=cp, maize_residue_pct=mp, supplement_pct=sp, other_pct=op,
            target_moisture_pct=moist, total_dry_kg_ref=ref_kg, ingredients_json=ing,
            is_illustrative=True, notes=notes, created_by_id=tech.id,
        )
        db.add(f)
        db.flush()
        form_map[code] = f

    # 7. Substrate Batches
    sub_spec = [
        ("SUB-2027-001", "UNIT-DEMO-00", "FORM-A", 82, 70, 20, 10, 100, 275, "Soaking, chopping, steam pasteurization (2h @ 85°C)", "completed", 65.0, 100, 0, 0),
        ("SUB-2027-002", "UNIT-DEMO-00", "FORM-B", 68, 96, 18, 6, 120, 330, "Hot-water soaking + drum pasteurization", "completed", 66.0, 120, 0, 0),
        ("SUB-2027-003", "UNIT-HZ-01", "FORM-A", 60, 70, 20, 10, 100, 280, "Solar drying + steam barrel pasteurization", "completed", 64.5, 100, 0, 0),
        ("SUB-2027-004", "UNIT-HZ-01", "FORM-B", 24, 88, 16.5, 5.5, 110, 305, "Steam barrel pasteurization", "completed", 65.5, 110, 0, 0),
        ("SUB-2027-005", "UNIT-HZ-02", "FORM-C", 48, 55, 30, 15, 100, 268, "Pre-drying + hot-water treatment", "completed", 63.8, 100, 0, 0),
        ("SUB-2027-006", "UNIT-HC-03", "FORM-A", 36, 70, 20, 10, 100, 272, "Steam pasteurization", "completed", 65.2, 80, 15, 5),
        ("SUB-2027-007", "UNIT-DEMO-00", "FORM-B", 16, 80, 15, 5, 100, 278, "Steam pasteurization", "completed", 65.0, 100, 0, 0),
        ("SUB-2027-008", "UNIT-HZ-02", "FORM-A", 6, 63, 18, 9, 90, 245, "Chopping & soaking (pasteurization scheduled)", "in_progress", 62.0, 0, 90, 0),
    ]
    sub_map: dict[str, SubstrateBatch] = {}
    for code, ucode, fcode, days_ago, ckg, okg, skg, dry_kg, wet_kg, method, pstat, moist, used, rem, rej in sub_spec:
        sb = SubstrateBatch(
            batch_code=code, unit_id=unit_map[ucode].id, formulation_id=form_map[fcode].id,
            preparation_date=today - timedelta(days=days_ago),
            coffee_waste_kg=ckg, other_residue_kg=okg, supplement_kg=skg,
            total_dry_kg=dry_kg, total_wet_kg=wet_kg, processing_method=method,
            pasteurization_status=pstat, moisture_pct=moist,
            quantity_used_kg=used, quantity_remaining_kg=rem, quantity_rejected_kg=rej,
            storage_condition="Covered raised rack, clean tarpaulin",
            recorded_by_id=tech.id,
        )
        db.add(sb)
        db.flush()
        sub_map[code] = sb

    # 8. Waste Collection records (coffee husks, parchment, pulp, maize, enset)
    wc_spec = [
        ("WC-2027-001", "UNIT-DEMO-00", "WS-003", "SUB-2027-001", "coffee_husk", 88, 120, 70, 4, "dry", 11.2, "Sidama Highlands Dry Mill #2", "Sun drying & screening", "Dry woven sacks, raised pallets"),
        ("WC-2027-002", "UNIT-DEMO-00", "WS-004", "SUB-2027-001", "maize_residue", 86, 45, 20, 2, "dry", 12.8, "Wondo-Dore Maize Group", "Chopping to 2–3 cm", "Dry ventilated store"),
        ("WC-2027-003", "UNIT-DEMO-00", "WS-001", "SUB-2027-002", "coffee_parchment", 72, 140, 106, 5, "dry", 10.5, "Dore Bafano Washing Station", "Screening & soaking", "Covered shed"),
        ("WC-2027-004", "UNIT-DEMO-00", "WS-002", "SUB-2027-002", "coffee_husk", 70, 110, 70, 0, "dry", 11.0, "Tula Cooperative Huller", "Drying & bagging", "Raised pallet rack"),
        ("WC-2027-005", "UNIT-HZ-01", "WS-001", "SUB-2027-003", "coffee_husk", 64, 135, 110, 6, "dry", 12.0, "Dore Bafano Washing Station", "Drying & chopping", "Community dry store"),
        ("WC-2027-006", "UNIT-HZ-01", "WS-004", "SUB-2027-003", "maize_residue", 62, 60, 36.5, 1.5, "dry", 13.0, "Wondo-Dore Maize Group", "Manual chopping", "Dry sacks"),
        ("WC-2027-007", "UNIT-HZ-01", "WS-003", "SUB-2027-004", "coffee_parchment", 28, 95, 52, 2, "dry", 10.8, "Sidama Highlands Dry Mill #2", "Screening & soaking", "Raised wooden rack"),
        ("WC-2027-008", "UNIT-HZ-02", "WS-001", "SUB-2027-005", "coffee_pulp", 54, 105, 55, 12, "moist", 38.0, "Dore Bafano Washing Station", "Solar drying (5 days)", "Drying beds -> dry sacks"),
        ("WC-2027-009", "UNIT-HZ-02", "WS-005", "SUB-2027-005", "enset_residue", 51, 35, 15, 0, "moist", 29.0, "Tabor Agro-Processing Coop", "Chopping & sun drying", "Shaded rack"),
        ("WC-2027-010", "UNIT-HC-03", "WS-002", "SUB-2027-006", "coffee_husk", 40, 125, 70, 3, "dry", 11.4, "Tula Cooperative Huller", "Drying & cleaning", "Elevated sacks, Room B"),
        ("WC-2027-011", "UNIT-HC-03", "WS-004", "SUB-2027-006", "maize_residue", 38, 40, 20, 1, "dry", 12.1, "Wondo-Dore Maize Group", "Chopping", "Dry store"),
        ("WC-2027-012", "UNIT-DEMO-00", "WS-004", "SUB-2027-007", "maize_residue", 18, 55, 33, 0, "dry", 11.9, "Wondo-Dore Maize Group", "Chopping & soaking", "Covered shed"),
        ("WC-2027-013", "UNIT-HZ-02", "WS-002", "SUB-2027-008", "coffee_husk", 8, 95, 63, 2, "dry", 11.6, "Tula Cooperative Huller", "Screening & soaking", "Covered pallet area"),
    ]
    for code, ucode, wscode, subcode, wtype, days_ago, qty, used, rej, mcond, mpct, supp, proc, stor in wc_spec:
        db.add(WasteCollection(
            record_code=code, unit_id=unit_map[ucode].id, waste_source_id=source_map[wscode].id,
            substrate_batch_id=sub_map[subcode].id, waste_type=wtype,
            collection_date=today - timedelta(days=days_ago),
            quantity_kg=qty, quantity_used_kg=used, quantity_rejected_kg=rej,
            moisture_condition=mcond, moisture_pct=mpct, supplier_label=supp,
            processing_method=proc, storage_condition=stor, storage_location="Unit Waste Bay",
            recorded_by_id=tech.id,
        ))

    # 9. Production Batches (SM-2027-001 .. SM-2027-008 across all lifecycle stages!)
    batches_spec = [
        ("SM-2027-001", "UNIT-DEMO-00", "Pleurotus ostreatus", "SUB-2027-001", "FORM-A", 100, 100, 5.0, 9, "completed", 82, 80, 58, 54, 24),
        ("SM-2027-002", "UNIT-DEMO-00", "Pleurotus ostreatus", "SUB-2027-002", "FORM-B", 120, 120, 6.0, 9, "completed", 68, 66, 44, 40, 10),
        ("SM-2027-003", "UNIT-HZ-01", "Pleurotus ostreatus", "SUB-2027-003", "FORM-A", 100, 100, 5.0, 9, "completed", 60, 58, 36, 33, 5),
        ("SM-2027-004", "UNIT-HZ-02", "Pleurotus pulmonarius", "SUB-2027-005", "FORM-C", 100, 100, 5.0, 7, "active", 48, 46, 25, 21, None),
        ("SM-2027-005", "UNIT-HC-03", "Pleurotus ostreatus", "SUB-2027-006", "FORM-A", 80, 80, 4.0, 6, "active", 36, 34, 13, 8, None),
        ("SM-2027-006", "UNIT-HZ-01", "Pleurotus ostreatus", "SUB-2027-004", "FORM-B", 110, 110, 5.5, 5, "active", 24, 22, None, None, None),
        ("SM-2027-007", "UNIT-DEMO-00", "Pleurotus ostreatus", "SUB-2027-007", "FORM-B", 100, 100, 5.0, 5, "active", 16, 14, None, None, None),
        ("SM-2027-008", "UNIT-HZ-02", "Pleurotus pulmonarius", "SUB-2027-008", "FORM-A", 90, 90, 4.5, 3, "active", 6, None, None, None, None),
    ]
    batch_map: dict[str, ProductionBatch] = {}
    for (bcode, ucode, strain, subcode, fcode, dry_kg, bags, spawn_kg, cur_stage, status,
         prep_ago, inoc_ago, inc_end_ago, fruit_ago, comp_ago) in batches_spec:
        b = ProductionBatch(
            batch_code=bcode, unit_id=unit_map[ucode].id, species="Oyster mushroom (Pleurotus)",
            strain=strain, substrate_batch_id=sub_map[subcode].id, formulation_id=form_map[fcode].id,
            spawn_source="ECUSTA-HLI Mycology Lab" if ucode == "UNIT-DEMO-00" else "ECUSTA-HLI Distribution Hub",
            spawn_quantity_kg=spawn_kg, substrate_dry_kg=dry_kg, total_bags=bags,
            current_stage=cur_stage, status=status,
            waste_collection_date=today - timedelta(days=prep_ago + 4),
            substrate_prep_date=today - timedelta(days=prep_ago),
            pasteurization_date=today - timedelta(days=prep_ago - 1) if cur_stage >= 3 else None,
            inoculation_date=today - timedelta(days=inoc_ago) if inoc_ago is not None else None,
            incubation_start_date=today - timedelta(days=inoc_ago) if inoc_ago is not None else None,
            incubation_end_date=today - timedelta(days=inc_end_ago) if inc_end_ago is not None else None,
            fruiting_start_date=today - timedelta(days=fruit_ago) if fruit_ago is not None else None,
            expected_harvest_date=(today - timedelta(days=fruit_ago - 6)) if fruit_ago is not None else (today + timedelta(days=14)),
            completion_date=today - timedelta(days=comp_ago) if comp_ago is not None else None,
            recorded_by_id=tech.id,
        )
        db.add(b)
        db.flush()
        batch_map[bcode] = b

        # Stage event timeline
        for st in range(1, cur_stage + 1):
            offset = max(0, prep_ago - (st - 1) * 6)
            db.add(BatchStageEvent(
                batch_id=b.id, stage_number=st, stage_name=STAGE_NAMES[st],
                entered_at=now - timedelta(days=offset),
                notes=f"Batch progressed to {STAGE_NAMES[st]}",
                recorded_by_id=tech.id,
            ))

    # 10. Harvest Records (SM-2027-001 produces exactly 80 kg on 100 kg dry => 80.0% BE matching spec example!)
    harvests_spec = [
        ("SM-2027-001", 49, 1, 38.0, "A", 92),
        ("SM-2027-001", 39, 2, 27.0, "A", 86),
        ("SM-2027-001", 28, 3, 15.0, "B", 68),
        ("SM-2027-002", 34, 1, 49.5, "A", 116),
        ("SM-2027-002", 24, 2, 34.0, "A", 108),
        ("SM-2027-002", 14, 3, 21.5, "B", 84),
        ("SM-2027-003", 28, 1, 36.5, "A", 90),
        ("SM-2027-003", 18, 2, 24.5, "A", 82),
        ("SM-2027-003", 8, 3, 12.5, "B", 60),
        ("SM-2027-004", 15, 1, 29.0, "A", 78),
        ("SM-2027-004", 6, 2, 18.5, "B", 62),
        ("SM-2027-005", 3, 1, 16.0, "A", 42),
    ]
    for bcode, days_ago, flush, qty, grade, bags in harvests_spec:
        b = batch_map[bcode]
        db.add(HarvestRecord(
            batch_id=b.id, unit_id=b.unit_id, harvest_date=today - timedelta(days=days_ago),
            flush_number=flush, fresh_yield_kg=qty, quality_grade=grade, bags_harvested=bags,
            recorded_by_id=leader_u1.id if b.unit_id == unit_map["UNIT-HZ-01"].id else tech.id,
        ))

    # 11. Contamination & Loss Records
    contam_spec = [
        ("SM-2027-001", 55, "contamination", "Trichoderma (green mold)", 4, 3.2, "medium", "Isolated and disposed outside growing room."),
        ("SM-2027-002", 42, "contamination", "Bacterial blotch (localized)", 3, 2.0, "low", "Reduced excessive misting and improved airflow."),
        ("SM-2027-003", 30, "contamination", "Trichoderma (green mold)", 7, 5.4, "medium", "Audited steam barrel sealing; disinfected rack."),
        ("SM-2027-004", 19, "contamination", "Penicillium mold (high pulp sugar)", 11, 8.6, "high", "Adjusted drying protocol for coffee pulp."),
        ("SM-2027-004", 10, "loss", "Edge drying during low RH afternoon", 0, 2.5, "low", "Increased afternoon misting schedule."),
        ("SM-2027-005", 5, "contamination", "Minor ink cap weed mold", 4, 2.8, "low", "Removed bags; inspected lime buffering."),
    ]
    for bcode, days_ago, rtype, cause, abags, loss, sev, act in contam_spec:
        b = batch_map[bcode]
        db.add(ContaminationRecord(
            batch_id=b.id, unit_id=b.unit_id, record_date=today - timedelta(days=days_ago),
            record_type=rtype, contaminant_or_cause=cause, affected_bags=abags,
            loss_kg=loss, severity=sev, action_taken=act, recorded_by_id=tech.id,
        ))

    # 12. Spent Mushroom Substrate (demonstrating mandatory quality assessment workflow!)
    db.add(SpentSubstrate(
        batch_id=batch_map["SM-2027-001"].id, unit_id=unit_map["UNIT-DEMO-00"].id,
        quantity_generated_kg=165.0, collection_date=today - timedelta(days=22),
        storage_method="Covered aerobic compost pit", composting_method="Co-composting with dry leaves (60 days)",
        reuse_destination="ECUSTA campus demonstration vegetable garden",
        quality_status="approved", ph_value=6.8, moisture_pct=42.0, maturity_visual_ok=True,
        quality_assessor="Ato Dawit Tadesse", quality_assessed_at=now - timedelta(days=6),
        quality_notes="Dark crumbly texture, neutral odor, no active mold observed, suitable as soil amendment.",
        quantity_reused_kg=150.0, quantity_discarded_kg=15.0, final_status="reused",
        recorded_by_id=tech.id,
    ))
    db.add(SpentSubstrate(
        batch_id=batch_map["SM-2027-002"].id, unit_id=unit_map["UNIT-DEMO-00"].id,
        quantity_generated_kg=190.0, collection_date=today - timedelta(days=9),
        storage_method="Covered windrow bay #2", composting_method="Active turning every 7 days",
        reuse_destination="Soil amendment trial (pending maturity check)",
        quality_status="pending_assessment", ph_value=None, moisture_pct=56.0, maturity_visual_ok=None,
        quality_notes="Awaiting 30-day maturity and pH assessment prior to field distribution.",
        quantity_reused_kg=0.0, quantity_discarded_kg=0.0, final_status="composting",
        recorded_by_id=tech.id,
    ))
    db.add(SpentSubstrate(
        batch_id=batch_map["SM-2027-003"].id, unit_id=unit_map["UNIT-HZ-01"].id,
        quantity_generated_kg=155.0, collection_date=today - timedelta(days=4),
        storage_method="Community compost bay", composting_method="Passive aerobic maturation",
        reuse_destination="Dore Bafano women's backyard garden",
        quality_status="approved", ph_value=6.5, moisture_pct=46.0, maturity_visual_ok=True,
        quality_assessor="Ato Dawit Tadesse", quality_assessed_at=now - timedelta(days=1),
        quality_notes="Passed maturity & visual inspection; approved for compost blending.",
        quantity_reused_kg=115.0, quantity_discarded_kg=8.0, final_status="reused",
        recorded_by_id=leader_u1.id,
    ))

    # 13. Sales Records (ETB — realistic local oyster mushroom pricing in Hawassa)
    sales_spec = [
        ("SAL-2027-001", "SM-2027-001", "UNIT-DEMO-00", "Fresh Oyster Mushroom", "fresh_oyster", 48, 80.0, 34.0, 3.0, 1.0, 420.0, "ECUSTA Staff Canteen", "institution"),
        ("SAL-2027-002", "SM-2027-001", "UNIT-DEMO-00", "Fresh Oyster Mushroom", "fresh_oyster", 37, 80.0, 26.0, 1.0, 0.5, 450.0, "Haile Resort Hawassa Kitchen", "hotel_restaurant"),
        ("SAL-2027-003", "SM-2027-001", "UNIT-DEMO-00", "Dried Oyster Mushroom", "dried_oyster", 25, 80.0, 12.0, 2.0, 0.5, 480.0, "Hawassa Organic Shop", "retailer"),
        ("SAL-2027-004", "SM-2027-002", "UNIT-DEMO-00", "Fresh Oyster Mushroom", "fresh_oyster", 32, 105.0, 46.0, 2.5, 1.0, 450.0, "Lakeview Hotel Hawassa", "hotel_restaurant"),
        ("SAL-2027-005", "SM-2027-002", "UNIT-DEMO-00", "Fresh Oyster Mushroom", "fresh_oyster", 21, 105.0, 33.0, 1.5, 0.5, 440.0, "Hawassa Central Market", "local_market"),
        ("SAL-2027-006", "SM-2027-002", "UNIT-DEMO-00", "Fresh Oyster Mushroom", "fresh_oyster", 12, 105.0, 18.0, 1.0, 0.5, 460.0, "ECUSTA Staff Canteen", "institution"),
        ("SAL-2027-007", "SM-2027-003", "UNIT-HZ-01", "Fresh Oyster Mushroom", "fresh_oyster", 26, 73.5, 34.0, 2.0, 0.5, 430.0, "Dore Bafano Local Market", "local_market"),
        ("SAL-2027-008", "SM-2027-003", "UNIT-HZ-01", "Fresh Oyster Mushroom", "fresh_oyster", 16, 73.5, 22.0, 1.5, 1.0, 455.0, "Tula Town Restaurants", "hotel_restaurant"),
        ("SAL-2027-009", "SM-2027-003", "UNIT-HZ-01", "Fresh Oyster Mushroom", "fresh_oyster", 6, 73.5, 11.0, 1.0, 0.0, 440.0, "Cooperative Households", "direct"),
        ("SAL-2027-010", "SM-2027-004", "UNIT-HZ-02", "Fresh Oyster Mushroom", "fresh_oyster", 13, 47.5, 26.0, 2.0, 1.0, 435.0, "Tula Market Vendors", "local_market"),
        ("SAL-2027-011", "SM-2027-004", "UNIT-HZ-02", "Fresh Oyster Mushroom", "fresh_oyster", 4, 47.5, 16.5, 1.0, 0.5, 445.0, "Local Cafes", "hotel_restaurant"),
        ("SAL-2027-012", "SM-2027-005", "UNIT-HC-03", "Fresh Oyster Mushroom", "fresh_oyster", 2, 16.0, 12.0, 1.5, 0.5, 460.0, "Tabor Neighborhood Market", "local_market"),
    ]
    for code, bcode, ucode, pname, ptype, days_ago, href, sold, ret, spoil, price, buyer, btype in sales_spec:
        db.add(Sale(
            sale_code=code, batch_id=batch_map[bcode].id, unit_id=unit_map[ucode].id,
            product_name=pname, product_type=ptype, sale_date=today - timedelta(days=days_ago),
            harvest_qty_ref_kg=href, quantity_sold_kg=sold, quantity_retained_kg=ret,
            quantity_spoiled_kg=spoil, unit_price_etb=price, revenue_etb=round(sold * price, 2),
            buyer_name=buyer, buyer_type=btype, recorded_by_id=leader_u1.id if ucode == "UNIT-HZ-01" else tech.id,
        ))

    # 14. Expenses Records (mix of variable and fixed costs so break-even computes transparently!)
    expenses_spec = [
        ("EXP-2027-001", "SM-2027-001", "UNIT-DEMO-00", 82, "spawn", "variable", "Pleurotus ostreatus grain spawn (5 kg)", 4500.0),
        ("EXP-2027-002", "SM-2027-001", "UNIT-DEMO-00", 80, "pasteurization_fuel", "variable", "Firewood & drum pasteurization fuel", 3200.0),
        ("EXP-2027-003", "SM-2027-001", "UNIT-DEMO-00", 79, "substrate_collection", "variable", "Coffee husk transport & poly bags", 2800.0),
        ("EXP-2027-004", "SM-2027-001", "UNIT-DEMO-00", 40, "packaging_transport", "variable", "Ventilated punnets & delivery", 2100.0),
        ("EXP-2027-005", "SM-2027-002", "UNIT-DEMO-00", 68, "spawn", "variable", "Grain spawn (6 kg)", 5400.0),
        ("EXP-2027-006", "SM-2027-002", "UNIT-DEMO-00", 65, "pasteurization_fuel", "variable", "Steam pasteurization fuel & water", 3500.0),
        ("EXP-2027-007", "SM-2027-002", "UNIT-DEMO-00", 25, "packaging_transport", "variable", "Packaging trays & hotel delivery", 2600.0),
        ("EXP-2027-008", None, "UNIT-DEMO-00", 30, "water_utilities", "fixed", "Monthly utilities, electricity & Wi-Fi data", 4800.0),
        ("EXP-2027-009", None, "UNIT-DEMO-00", 20, "equipment_maintenance", "fixed", "Misting pump & enclosure maintenance", 3600.0),
        ("EXP-2027-010", "SM-2027-003", "UNIT-HZ-01", 60, "spawn", "variable", "Grain spawn (5 kg)", 4500.0),
        ("EXP-2027-011", "SM-2027-003", "UNIT-HZ-01", 58, "labor", "variable", "Substrate prep & bagging labor stipends", 4200.0),
        ("EXP-2027-012", "SM-2027-003", "UNIT-HZ-01", 18, "packaging_transport", "variable", "Market baskets & transport to Hawassa", 1950.0),
        ("EXP-2027-013", None, "UNIT-HZ-01", 15, "water_utilities", "fixed", "Monthly room water & connectivity", 2400.0),
        ("EXP-2027-014", "SM-2027-004", "UNIT-HZ-02", 48, "spawn", "variable", "P. pulmonarius grain spawn (5 kg)", 4600.0),
        ("EXP-2027-015", "SM-2027-004", "UNIT-HZ-02", 45, "substrate_collection", "variable", "Coffee pulp hauling & drying trays", 2700.0),
        ("EXP-2027-016", None, "UNIT-HZ-02", 14, "water_utilities", "fixed", "Unit water & mobile data bundle", 1900.0),
        ("EXP-2027-017", "SM-2027-005", "UNIT-HC-03", 36, "spawn", "variable", "Grain spawn (4 kg)", 3600.0),
        ("EXP-2027-018", "SM-2027-005", "UNIT-HC-03", 34, "pasteurization_fuel", "variable", "Fuel & poly bags", 2400.0),
        ("EXP-2027-019", None, "UNIT-HC-03", 10, "water_utilities", "fixed", "Room water & electricity share", 1700.0),
    ]
    for code, bcode, ucode, days_ago, cat, ctype, desc, amt in expenses_spec:
        db.add(Expense(
            expense_code=code, batch_id=batch_map[bcode].id if bcode else None,
            unit_id=unit_map[ucode].id, expense_date=today - timedelta(days=days_ago),
            category=cat, cost_type=ctype, description=desc, amount_etb=amt,
            receipt_ref=f"RCPT-{code[-3:]}", recorded_by_id=tech.id,
        ))

    # 15. Training records (aggregate counts — protecting individual PII!)
    trainings_spec = [
        ("TRN-2027-001", "UNIT-DEMO-00", "Coffee-Waste Substrate Preparation & Pasteurization", 70, "Substrate & Hygiene", "Dr. Alemayehu Bekele", 22, 14, 6, "ECUSTA-HLI Training Hall"),
        ("TRN-2027-002", "UNIT-HZ-01", "Oyster Mushroom Cultivation & Contamination Control", 46, "Batch Management", "Ato Dawit Tadesse", 18, 11, 4, "Dore Bafano Community Center"),
        ("TRN-2027-003", "UNIT-HZ-02", "IoT Dashboard, Thresholds & Alert Response", 26, "Digital Monitoring", "Eng. Hanna Girma", 12, 13, 3, "Tula Cooperative Office"),
        ("TRN-2027-004", "UNIT-HC-03", "Post-Harvest Handling, Pricing & SMS Composting", 11, "Enterprise & Circularity", "W/ro Tigist Haile", 15, 9, 4, "Tabor Sub-city Hall"),
    ]
    for code, ucode, title, days_ago, topic, fac, wc, yc, mc, loc in trainings_spec:
        db.add(Training(
            session_code=code, unit_id=unit_map[ucode].id, title=title,
            session_date=today - timedelta(days=days_ago), topic=topic, facilitator=fac,
            women_count=wc, youth_count=yc, men_count=mc, total_participants=wc + yc + mc,
            location=loc, notes="Attendance aggregated to protect participant personal information.",
            recorded_by_id=tech.id,
        ))

    # 16. Waste Baseline Evidence (for Indicator #10)
    db.add(WasteBaseline(
        unit_id=None, baseline_date=today - timedelta(days=90),
        unmanaged_waste_kg_per_month=1850.0,
        evidence_source="Illustrative Sidama Cooperative Pre-Project Estimate (to be replaced by GEF field baseline survey)",
        verified=False,
        notes="Mark verified=true once formal baseline assessment report is signed off.",
        updated_by_id=admin.id,
    ))

    # 17. Sensor Readings (last 7 days hourly + last 3 hours every 10 min for rich "Last hour" / "24h" / "7d" / "30d" charts!)
    # Also sprinkle realistic anomalies (RH drop & afternoon heat spike) and offline-synced records!
    profile = {
        "ESP32-ECUSTA-01": (21.6, 84.5, 760, 22.4, "SM-2027-001"),  # Fruiting
        "ESP32-ECUSTA-02": (24.0, 68.5, None, 26.1, "SM-2027-007"),  # Incubation
        "ESP32-DORE-01": (22.3, 81.0, None, 23.2, "SM-2027-006"),    # Growing room
        "ESP32-TULA-01": (23.8, 78.5, None, None, "SM-2027-004"),    # Growing room
        "ESP32-TABOR-01": (22.8, 79.0, None, 23.6, "SM-2027-005"),   # Offline since 48m ago
    }

    for uid, (base_t, base_h, base_co2, base_sub, bcode) in profile.items():
        s = sensor_map[uid]
        batch_id = batch_map[bcode].id
        end_offset_min = 48 if uid == "ESP32-TABOR-01" else 2

        timestamps: list[tuple[datetime, bool]] = []
        # 30 days back to 7 days back: every 6 hours
        for h in range(30 * 24, 7 * 24, -6):
            timestamps.append((now - timedelta(hours=h), False))
        # 7 days back to 3 hours back: every 2 hours
        for h in range(7 * 24, 3, -2):
            offline_flag = (uid == "ESP32-DORE-01" and 3 <= h <= 11)  # Demonstrate offline buffered sync!
            timestamps.append((now - timedelta(hours=h), offline_flag))
        # Last 3 hours: every 10 min
        for m in range(180, end_offset_min - 1, -10):
            timestamps.append((now - timedelta(minutes=m), False))

        last_reading_obj = None
        for idx, (ts, is_offline_sync) in enumerate(timestamps):
            hour_of_day = ts.hour + ts.minute / 60.0
            diurnal = math.sin((hour_of_day - 8) / 24.0 * 2 * math.pi)
            temp = base_t + 2.1 * diurnal + rng.uniform(-0.6, 0.6)
            hum = base_h - 4.8 * diurnal + rng.uniform(-2.0, 2.0)
            co2 = (base_co2 + 120 * math.cos(hour_of_day / 24.0 * 2 * math.pi) + rng.uniform(-45, 45)) if base_co2 else None
            sub_t = (base_sub + 1.1 * diurnal + rng.uniform(-0.3, 0.3)) if base_sub is not None else None

            # Inject realistic demonstration anomalies over last 2–48h so alerts & advisory recommendations populate!
            if uid == "ESP32-DORE-01" and (now - ts) < timedelta(hours=36) and (13 <= ts.hour <= 15):
                hum = 69.5 + rng.uniform(-1.5, 1.5)
                temp = 26.8 + rng.uniform(-0.4, 0.6)
            if uid == "ESP32-ECUSTA-01" and idx == len(timestamps) - 3:
                hum = 74.2
                co2 = 1280.0
            if uid == "ESP32-TULA-01" and (now - ts) < timedelta(hours=24) and ts.hour in (14, 15):
                hum = 71.0 + rng.uniform(-1.0, 1.0)
            if uid == "ESP32-ECUSTA-02" and (now - ts) < timedelta(hours=18) and ts.hour == 15:
                temp = 27.6

            hum = round(max(30.0, min(98.5, hum)), 1)
            temp = round(temp, 1)
            co2 = round(co2, 0) if co2 is not None else None
            sub_t = round(sub_t, 1) if sub_t is not None else None

            rec = SensorReading(
                client_reading_id=f"seed-{uid}-{int(ts.timestamp())}",
                sensor_id=s.id,
                unit_id=s.unit_id,
                batch_id=batch_id,
                recorded_at=ts,
                received_at=(ts + timedelta(hours=4)) if is_offline_sync else (ts + timedelta(seconds=2)),
                synced_from_offline=is_offline_sync,
                temperature_c=temp,
                humidity_pct=hum,
                co2_ppm=co2,
                substrate_temp_c=sub_t,
                rssi_dbm=rng.randint(-76, -52),
                battery_v=round(rng.uniform(3.85, 4.18), 2),
                is_valid=True,
            )
            db.add(rec)
            db.flush()
            last_reading_obj = rec
            # Evaluate alerts only on recent 24h with 12h dedup so demo alert panel stays crisp & readable
            if (now - ts) <= timedelta(hours=24):
                evaluate_reading_alerts(db, s, rec, dedup_minutes=720)

    # Add an offline alert for ESP32-TABOR-01
    db.add(Alert(
        unit_id=unit_map["UNIT-HC-03"].id,
        sensor_id=sensor_map["ESP32-TABOR-01"].id,
        alert_type="sensor_offline",
        severity="warning",
        message="Warning: Tabor Unit ESP32 node has not reported for 48 minutes. Device may be buffering locally to microSD.",
        recommended_action="Check Wi-Fi router power and ESP32 enclosure LED. Readings will auto-sync upon reconnection.",
        status="open",
        created_at=now - timedelta(minutes=30),
    ))

    db.add(SystemMeta(key="data_mode", value="demo_seed"))
    db.add(AuditLog(
        user_id=admin.id, username=admin.username, role=admin.role,
        action="SEED_INITIALIZED", entity_type="system", entity_id="demo_seed",
        details_json={"note": "Illustrative Sidama pilot dataset initialized for GEF SGP OP8 prototype demo."},
    ))
    db.commit()

    # Generate one initial Monthly Report snapshot
    p_start = today.replace(day=1)
    p_end = today
    summary = {
        "provenance": {"mode": "demo_seed", "is_illustrative_seed": True},
        "environmental": compute_environmental_indicators(db),
        "production": compute_yield_analytics(db),
        "finance": compute_finance_summary(db),
    }
    db.add(Report(
        report_code=f"RPT-{today.strftime('%Y%m')}-001",
        report_type="monthly",
        title=f"Monthly Circular Bioeconomy Progress Report ({today.strftime('%B %Y')})",
        period_start=p_start,
        period_end=p_end,
        unit_id=None,
        summary_json=summary,
        generated_by_id=admin.id,
    ))
    db.commit()

    return {
        "seeded": True,
        "message": "Illustrative demo dataset loaded successfully.",
        "units": len(unit_map),
        "users": len(user_map),
        "sensors": len(sensor_map),
        "batches": len(batch_map),
    }
