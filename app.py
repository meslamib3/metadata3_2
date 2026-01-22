# app.py
# Run: streamlit run app.py

import os
import json
import uuid
import base64
import datetime as dt
from typing import Dict, Any, List, Optional, Tuple

import pandas as pd
import streamlit as st

from rdflib import Graph, Namespace, URIRef, Literal, BNode
from rdflib.namespace import RDF, RDFS, XSD, DCTERMS

# -----------------------------
# Constants / categories
# -----------------------------
CATEGORIES = [
    "1. Method identity",
    "2. Provenance and administrative",
    "3. Object of study",
    "4. Inputs and consumables",
    "5. Instrument, setup, and configuration",
    "6. Workflow and protocol steps",
    "7. Operating conditions and control parameters",
    "8. Outputs and data products",
    "9. Quality, uncertainty, reproducibility",
    "10. Safety and compliance (optional)",
]

METHOD_FAMILIES = ["computational", "experimental_characterization", "manufacturing_synthesis"]

DEFAULT_BASE_IRI = "https://w3id.org/h2kg/method-metadata#"

COMMON_UNITS = [
    "unitless", "%", "K", "degC", "bar", "Pa", "s", "min", "h",
    "V", "mV", "A", "mA", "ohm", "Hz",
    "mA/cm2", "A/cm2",
    "rpm",
    "mg/cm2", "g", "mg", "mL", "L", "mol/L", "M",
]

# -----------------------------
# Paths / bootstrap
# -----------------------------
DATA_DIR = "data"
CONFIG_DIR = "config"
EXPORT_DIR = "exports"
OVERRIDE_DIR = os.path.join(CONFIG_DIR, "method_overrides")

CATALOG_PATH = os.path.join(DATA_DIR, "method_catalog.csv")
CORE_SCHEMA_PATH = os.path.join(CONFIG_DIR, "schema_core.json")
EXT_COMP_PATH = os.path.join(CONFIG_DIR, "schema_extension_computational.json")
EXT_EXP_PATH = os.path.join(CONFIG_DIR, "schema_extension_experimental.json")
EXT_MAN_PATH = os.path.join(CONFIG_DIR, "schema_extension_manufacturing.json")


def ensure_dirs():
    for p in [DATA_DIR, CONFIG_DIR, EXPORT_DIR, OVERRIDE_DIR]:
        os.makedirs(p, exist_ok=True)


def write_json(path: str, obj: Any):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def read_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def bootstrap_default_catalog():
    if os.path.exists(CATALOG_PATH):
        return
    # Minimal sample catalog; replace with your real 120-method file
    df = pd.DataFrame([
        {
            "method_id": "CEA-Exp-fib-sem-cl",
            "method_name": "FIB-SEM on CL material",
            "method_family": "experimental_characterization",
            "description": "3D image of CL porosity with ~5 nm voxel size (example).",
            "doi_or_url": "https://doi.org/10.1016/j.ijhydene.2024.07.097",
            "status": "Established",
            "trl_note": "Available at CEA",
            "typical_time": "about 1 week",
            "training": "trained operator needed",
            "applicable_systems": "PEFC",
        },
        {
            "method_id": "FZJ-IET-3-Mod-mea-water-transport-eis-model",
            "method_name": "1D MEA water transport EIS model",
            "method_family": "computational",
            "description": "Predict EIS considering transient water saturation variations.",
            "doi_or_url": "https://doi.org/10.1149/1945-7111/ad5efd",
            "status": "Under development",
            "trl_note": "code in Python (example)",
            "typical_time": "minutes",
            "training": "modeling proficiency",
            "applicable_systems": "PEFC",
        },
        {
            "method_id": "CEA-Exp-blade-coating-decal-transfer-ref-pefc-ccm",
            "method_name": "Blade coating + decal transfer for PEFC CCM",
            "method_family": "manufacturing_synthesis",
            "description": "Fabricate CCM for reference PEFC.",
            "doi_or_url": "",
            "status": "Established",
            "trl_note": "CEA protocol",
            "typical_time": "8h for 10 CCM",
            "training": "manufacturing proficiency",
            "applicable_systems": "PEFC",
        },
    ])
    df.to_csv(CATALOG_PATH, index=False)


def bootstrap_default_schemas():
    if not os.path.exists(CORE_SCHEMA_PATH):
        core = default_core_schema()
        write_json(CORE_SCHEMA_PATH, core)
    if not os.path.exists(EXT_COMP_PATH):
        write_json(EXT_COMP_PATH, default_extension_schema("computational"))
    if not os.path.exists(EXT_EXP_PATH):
        write_json(EXT_EXP_PATH, default_extension_schema("experimental_characterization"))
    if not os.path.exists(EXT_MAN_PATH):
        write_json(EXT_MAN_PATH, default_extension_schema("manufacturing_synthesis"))


# -----------------------------
# Schema model
# -----------------------------
def default_core_schema() -> Dict[str, Any]:
    """
    Template-driven field schema per category.
    Each field:
      key, label, type, required, help, options, unit_allowed, multi
    """
    return {
        "version": "1.0",
        "base_iri": DEFAULT_BASE_IRI,
        "categories": {
            "1. Method identity": [
                {"key": "method_name", "label": "Method name", "type": "text", "required": True,
                 "help": "Human-readable method name."},
                {"key": "method_id", "label": "Method ID", "type": "text", "required": True,
                 "help": "Pre-approved ID from catalog (auto-filled)."},
                {"key": "method_family", "label": "Method family", "type": "select", "required": True,
                 "options": METHOD_FAMILIES, "help": "Computational / Experimental characterization / Manufacturing."},
                {"key": "purpose", "label": "Purpose / intended use", "type": "textarea", "required": True,
                 "help": "What question does this method answer? What does it produce?"},
                {"key": "doi_or_url", "label": "Reference DOI / URL", "type": "text", "required": False,
                 "help": "Paper DOI or protocol link."},
                {"key": "status", "label": "Maturity status", "type": "select", "required": False,
                 "options": ["Established", "Under development", "In validation", "Deprecated"],
                 "help": "Operational maturity."},
            ],
            "2. Provenance and administrative": [
                {"key": "workflow_id", "label": "Workflow ID", "type": "text", "required": True,
                 "help": "Auto-generated identifier for this workflow."},
                {"key": "project", "label": "Project / program", "type": "text", "required": False,
                 "help": "e.g., DECODE, internal project name."},
                {"key": "organization", "label": "Organization / lab", "type": "text", "required": True,
                 "help": "Where this was done."},
                {"key": "operator_role", "label": "Operator role", "type": "select", "required": False,
                 "options": ["researcher", "technician", "engineer", "student", "automation", "other"]},
                {"key": "operator_name", "label": "Operator name (optional)", "type": "text", "required": False,
                 "help": "If privacy matters, use a role or internal ID."},
                {"key": "date_start", "label": "Start date", "type": "date", "required": True},
                {"key": "date_end", "label": "End date", "type": "date", "required": False},
                {"key": "protocol_version", "label": "Protocol version", "type": "text", "required": False},
                {"key": "software_version", "label": "Software version (if applicable)", "type": "text", "required": False},
            ],
            "3. Object of study": [
                {"key": "sample_id", "label": "Sample / specimen ID", "type": "text", "required": True,
                 "help": "Unique identifier of sample or model system."},
                {"key": "sample_type", "label": "Sample type", "type": "select", "required": True,
                 "options": ["catalyst_layer", "ccm", "mea", "gdl", "membrane", "electrode", "ink", "powder", "other"]},
                {"key": "system_context", "label": "System context", "type": "select", "required": False,
                 "options": ["PEFC", "PEMWE", "AEMWE", "AEFC", "general", "other"]},
                {"key": "composition_summary", "label": "Composition summary", "type": "textarea", "required": False},
                {"key": "geometry_summary", "label": "Geometry / dimensions summary", "type": "textarea", "required": False},
                {"key": "pretreatment_history", "label": "Pre-treatment / history", "type": "textarea", "required": False,
                 "help": "Conditioning cycles, aging protocol, drying, embedding, etc."},
            ],
            "4. Inputs and consumables": [
                {"key": "inputs_table", "label": "Inputs list (materials/data)", "type": "table", "required": False,
                 "help": "List reagents, gases, electrolyte, or input models/files.",
                 "columns": [
                     {"key": "name", "label": "Name", "type": "text"},
                     {"key": "role", "label": "Role", "type": "select", "options": ["reagent", "electrolyte", "gas", "substrate", "model_input", "other"]},
                     {"key": "supplier", "label": "Supplier", "type": "text"},
                     {"key": "purity", "label": "Purity", "type": "text"},
                     {"key": "amount", "label": "Amount", "type": "number"},
                     {"key": "unit", "label": "Unit", "type": "select", "options": COMMON_UNITS},
                 ]},
            ],
            "5. Instrument, setup, and configuration": [
                {"key": "instrument_model", "label": "Instrument model / setup name", "type": "text", "required": False},
                {"key": "instrument_id", "label": "Instrument ID / asset tag", "type": "text", "required": False},
                {"key": "calibration_status", "label": "Calibration status", "type": "select", "required": False,
                 "options": ["calibrated", "not_calibrated", "unknown"]},
                {"key": "setup_notes", "label": "Setup configuration notes", "type": "textarea", "required": False},
                {"key": "reference_scale", "label": "Reference scale (electrochem)", "type": "select", "required": False,
                 "options": ["RHE", "SHE", "Ag/AgCl", "Hg/HgO", "none", "other"]},
                {"key": "ir_compensation", "label": "iR compensation approach", "type": "select", "required": False,
                 "options": ["none", "manual", "positive_feedback", "current_interrupt", "other"]},
            ],
            "6. Workflow and protocol steps": [
                {"key": "protocol_steps", "label": "Protocol steps (ordered)", "type": "list", "required": True,
                 "help": "Write the ordered steps (short). One per line."},
                {"key": "step_parameters_table", "label": "Step parameters (optional)", "type": "table", "required": False,
                 "columns": [
                     {"key": "step", "label": "Step #", "type": "number"},
                     {"key": "parameter", "label": "Parameter", "type": "text"},
                     {"key": "value", "label": "Value", "type": "number"},
                     {"key": "unit", "label": "Unit", "type": "select", "options": COMMON_UNITS},
                     {"key": "notes", "label": "Notes", "type": "text"},
                 ]},
            ],
            "7. Operating conditions and control parameters": [
                {"key": "conditions_table", "label": "Operating conditions", "type": "table", "required": False,
                 "help": "Record temperature, pressure, RH, scan rate, rotation rate, flows, etc.",
                 "columns": [
                     {"key": "name", "label": "Condition", "type": "text"},
                     {"key": "value", "label": "Value", "type": "number"},
                     {"key": "unit", "label": "Unit", "type": "select", "options": COMMON_UNITS},
                     {"key": "controlled", "label": "Controlled?", "type": "boolean"},
                     {"key": "notes", "label": "Notes", "type": "text"},
                 ]},
            ],
            "8. Outputs and data products": [
                {"key": "outputs_table", "label": "Outputs / data products", "type": "table", "required": True,
                 "help": "At minimum: record at least one output (raw data or derived).",
                 "columns": [
                     {"key": "name", "label": "Output name", "type": "text"},
                     {"key": "type", "label": "Type", "type": "select",
                      "options": ["raw_data", "processed_data", "figure", "model_output", "metric", "other"]},
                     {"key": "format", "label": "Format", "type": "select",
                      "options": ["CSV", "TXT", "HDF5", "PNG", "TIFF", "PDF", "JSON", "CIF", "VTK", "other"]},
                     {"key": "location", "label": "File path / URL", "type": "text"},
                     {"key": "description", "label": "Description", "type": "text"},
                 ]},
                {"key": "derived_metrics_table", "label": "Derived metrics", "type": "table", "required": False,
                 "columns": [
                     {"key": "metric", "label": "Metric", "type": "text"},
                     {"key": "value", "label": "Value", "type": "number"},
                     {"key": "unit", "label": "Unit", "type": "select", "options": COMMON_UNITS},
                     {"key": "method", "label": "How computed", "type": "text"},
                 ]},
            ],
            "9. Quality, uncertainty, reproducibility": [
                {"key": "replicates", "label": "Replicates / repeats", "type": "number", "required": False,
                 "help": "How many repeats?"},
                {"key": "uncertainty_notes", "label": "Uncertainty / error model", "type": "textarea", "required": False},
                {"key": "acceptance_criteria", "label": "Acceptance criteria", "type": "textarea", "required": False},
                {"key": "known_failure_modes", "label": "Known failure modes / troubleshooting", "type": "textarea", "required": False},
            ],
            "10. Safety and compliance (optional)": [
                {"key": "hazards", "label": "Hazards", "type": "multiselect", "required": False,
                 "options": ["flammable_gas", "high_pressure", "high_voltage", "toxic_chemicals", "corrosive", "nanoparticles", "laser", "vacuum", "cryogenic", "other"]},
                {"key": "ppe", "label": "PPE", "type": "multiselect", "required": False,
                 "options": ["gloves", "goggles", "lab_coat", "face_shield", "respirator", "hearing_protection", "other"]},
                {"key": "waste_stream", "label": "Waste stream / disposal", "type": "textarea", "required": False},
                {"key": "compliance_tags", "label": "Compliance tags", "type": "text", "required": False},
            ],
        }
    }


def default_extension_schema(family: str) -> Dict[str, Any]:
    """
    Extension blocks per method_family.
    Users will see this as an extra "Method-specific" expander.
    """
    if family == "computational":
        return {
            "version": "1.0",
            "family": "computational",
            "fields": [
                {"key": "software_name", "label": "Software name", "type": "text", "required": True},
                {"key": "solver_type", "label": "Solver / method", "type": "select", "required": False,
                 "options": ["DFT", "CFD", "FEM", "MD", "KMC", "network_model", "other"]},
                {"key": "hardware", "label": "Hardware / HPC", "type": "text", "required": False},
                {"key": "convergence", "label": "Convergence criteria", "type": "textarea", "required": False},
                {"key": "numerical_parameters", "label": "Numerical parameters", "type": "textarea", "required": False},
                {"key": "input_files", "label": "Input files (paths/URLs)", "type": "list", "required": False},
            ],
        }
    if family == "experimental_characterization":
        return {
            "version": "1.0",
            "family": "experimental_characterization",
            "fields": [
                {"key": "cell_type", "label": "Cell / fixture type", "type": "select", "required": False,
                 "options": ["RDE", "RRDE", "GDE", "single_cell", "segmented_cell", "ex_situ_fixture", "other"]},
                {"key": "electrolyte", "label": "Electrolyte (composition)", "type": "text", "required": False},
                {"key": "reference_electrode", "label": "Reference electrode", "type": "text", "required": False},
                {"key": "working_electrode", "label": "Working electrode", "type": "text", "required": False},
                {"key": "counter_electrode", "label": "Counter electrode", "type": "text", "required": False},
                {"key": "measurement_sequence", "label": "Measurement sequence", "type": "list", "required": False},
            ],
        }
    if family == "manufacturing_synthesis":
        return {
            "version": "1.0",
            "family": "manufacturing_synthesis",
            "fields": [
                {"key": "process_type", "label": "Process type", "type": "select", "required": False,
                 "options": ["ink_preparation", "coating", "drying", "hot_press", "decal_transfer", "assembly", "other"]},
                {"key": "batch_size", "label": "Batch size", "type": "number", "required": False},
                {"key": "batch_unit", "label": "Batch unit", "type": "select", "required": False, "options": ["g", "mL", "count", "cm2", "other"]},
                {"key": "environment_notes", "label": "Environment notes", "type": "textarea", "required": False},
                {"key": "critical_process_window", "label": "Critical process window", "type": "textarea", "required": False},
            ],
        }
    # fallback
    return {"version": "1.0", "family": family, "fields": []}


def load_all_schemas() -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    core = read_json(CORE_SCHEMA_PATH)
    ext_comp = read_json(EXT_COMP_PATH)
    ext_exp = read_json(EXT_EXP_PATH)
    ext_man = read_json(EXT_MAN_PATH)
    return core, ext_comp, ext_exp, ext_man


# -----------------------------
# Catalog loading
# -----------------------------
def load_catalog_from_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    # normalize
    for col in ["method_id", "method_name", "method_family"]:
        if col not in df.columns:
            raise ValueError(f"Catalog missing required column: {col}")
    df["method_family"] = df["method_family"].astype(str).str.strip()
    df["method_id"] = df["method_id"].astype(str).str.strip()
    df["method_name"] = df["method_name"].astype(str).str.strip()
    return df


def parse_uploaded_catalog(uploaded) -> pd.DataFrame:
    # supports CSV or Excel
    name = uploaded.name.lower()
    if name.endswith(".csv"):
        df = pd.read_csv(uploaded)
    elif name.endswith(".xlsx") or name.endswith(".xls"):
        df = pd.read_excel(uploaded)
    else:
        raise ValueError("Upload must be CSV or XLSX.")
    # normalize column names
    df.columns = [c.strip() for c in df.columns]
    # try to map common variants
    col_map = {}
    for c in df.columns:
        lc = c.lower()
        if lc in ["method_id", "id", "methodcode", "code"]:
            col_map[c] = "method_id"
        if lc in ["method_name", "name", "method"]:
            col_map[c] = "method_name"
        if lc in ["method_family", "family", "category", "method_category"]:
            col_map[c] = "method_family"
        if lc in ["doi", "doi_or_url", "url", "reference"]:
            col_map[c] = "doi_or_url"
        if lc in ["description", "desc", "purpose"]:
            col_map[c] = "description"
    df = df.rename(columns=col_map)
    for col in ["method_id", "method_name", "method_family"]:
        if col not in df.columns:
            raise ValueError(f"Uploaded catalog must contain: method_id, method_name, method_family. Missing: {col}")
    df["method_family"] = df["method_family"].astype(str).str.strip()
    df["method_id"] = df["method_id"].astype(str).str.strip()
    df["method_name"] = df["method_name"].astype(str).str.strip()
    return df


# -----------------------------
# Form rendering
# -----------------------------
def render_field(field: Dict[str, Any], key_prefix: str, existing_value: Any):
    fkey = field["key"]
    label = field.get("label", fkey)
    ftype = field.get("type", "text")
    required = bool(field.get("required", False))
    help_txt = field.get("help", None)

    skey = f"{key_prefix}__{fkey}"

    # helpers
    def label_req(x: str) -> str:
        return f"{x} *" if required else x

    if ftype == "text":
        return st.text_input(label_req(label), value=existing_value or "", key=skey, help=help_txt)
    if ftype == "textarea":
        return st.text_area(label_req(label), value=existing_value or "", key=skey, help=help_txt, height=110)
    if ftype == "number":
        # allow blank
        if existing_value in ["", None]:
            return st.number_input(label_req(label), value=0.0, step=1.0, key=skey, help=help_txt)
        try:
            val = float(existing_value)
        except Exception:
            val = 0.0
        return st.number_input(label_req(label), value=val, step=1.0, key=skey, help=help_txt)
    if ftype == "boolean":
        return st.checkbox(label_req(label), value=bool(existing_value) if existing_value is not None else False, key=skey, help=help_txt)
    if ftype == "date":
        if isinstance(existing_value, str) and existing_value:
            try:
                d = dt.date.fromisoformat(existing_value)
            except Exception:
                d = dt.date.today()
        elif isinstance(existing_value, dt.date):
            d = existing_value
        else:
            d = dt.date.today()
        return st.date_input(label_req(label), value=d, key=skey, help=help_txt)
    if ftype == "select":
        options = field.get("options", [])
        if not options:
            options = ["(none)"]
        default = existing_value if existing_value in options else (options[0] if options else "")
        return st.selectbox(label_req(label), options=options, index=options.index(default), key=skey, help=help_txt)
    if ftype == "multiselect":
        options = field.get("options", [])
        default = []
        if isinstance(existing_value, list):
            default = [x for x in existing_value if x in options]
        return st.multiselect(label_req(label), options=options, default=default, key=skey, help=help_txt)
    if ftype == "list":
        # stored as list of strings; edited as textarea lines
        if isinstance(existing_value, list):
            text = "\n".join([str(x) for x in existing_value])
        else:
            text = str(existing_value or "")
        out = st.text_area(label_req(label), value=text, key=skey, help=help_txt, height=130)
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        return lines
    if ftype == "table":
        columns = field.get("columns", [])
        if isinstance(existing_value, list):
            df = pd.DataFrame(existing_value)
        else:
            df = pd.DataFrame(columns=[c["key"] for c in columns])

        # ensure columns exist
        for c in columns:
            if c["key"] not in df.columns:
                df[c["key"]] = None

        edited = st.data_editor(
            df,
            use_container_width=True,
            num_rows="dynamic",
            key=skey,
        )
        # convert back to list of dicts
        out_rows = []
        for _, row in edited.iterrows():
            row_obj = {}
            empty = True
            for c in columns:
                v = row.get(c["key"], None)
                if pd.isna(v):
                    v = None
                if v not in [None, "", [], {}]:
                    empty = False
                row_obj[c["key"]] = v
            if not empty:
                out_rows.append(row_obj)
        return out_rows

    # fallback
    return st.text_input(label_req(label), value=str(existing_value or ""), key=skey, help=help_txt)


def gather_rendered_values(schema_fields: List[Dict[str, Any]], key_prefix: str) -> Dict[str, Any]:
    out = {}
    for f in schema_fields:
        fkey = f["key"]
        skey = f"{key_prefix}__{fkey}"
        # Streamlit stores by skey
        if f.get("type") == "date":
            v = st.session_state.get(skey)
            if isinstance(v, dt.date):
                out[fkey] = v.isoformat()
            else:
                out[fkey] = v
        else:
            out[fkey] = st.session_state.get(skey)
    return out


def validate_required(schema_fields: List[Dict[str, Any]], values: Dict[str, Any]) -> List[str]:
    missing = []
    for f in schema_fields:
        if not f.get("required"):
            continue
        k = f["key"]
        v = values.get(k)
        if v is None:
            missing.append(k)
            continue
        if isinstance(v, str) and not v.strip():
            missing.append(k)
            continue
        if isinstance(v, list) and len(v) == 0:
            missing.append(k)
            continue
    return missing


# -----------------------------
# Method override schema
# -----------------------------
def load_method_override(method_id: str) -> Optional[Dict[str, Any]]:
    fp = os.path.join(OVERRIDE_DIR, f"{method_id}.json")
    if os.path.exists(fp):
        try:
            return read_json(fp)
        except Exception:
            return None
    return None


# -----------------------------
# Exports
# -----------------------------
def export_workflow_json(workflow: Dict[str, Any]) -> str:
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"workflow_{workflow.get('workflow_id','wf')}_{ts}.json"
    path = os.path.join(EXPORT_DIR, fname)
    write_json(path, workflow)
    return path


def workflow_to_rdf(workflow: Dict[str, Any], base_iri: str) -> Graph:
    g = Graph()
    BASE = Namespace(base_iri)
    PROV = Namespace("http://www.w3.org/ns/prov#")
    DCAT = Namespace("http://www.w3.org/ns/dcat#")

    g.bind("base", BASE)
    g.bind("prov", PROV)
    g.bind("dcterms", DCTERMS)
    g.bind("dcat", DCAT)

    wf_id = workflow.get("workflow_id") or str(uuid.uuid4())
    wf_uri = BASE[f"Workflow/{wf_id}"]
    g.add((wf_uri, RDF.type, BASE.Workflow))
    g.add((wf_uri, DCTERMS.identifier, Literal(wf_id)))
    g.add((wf_uri, RDFS.label, Literal(workflow.get("title", f"Workflow {wf_id}"))))
    g.add((wf_uri, DCTERMS.created, Literal(workflow.get("created_at", dt.date.today().isoformat()), datatype=XSD.date)))

    org = workflow.get("organization")
    if org:
        g.add((wf_uri, DCTERMS.publisher, Literal(org)))

    # Steps
    for step in workflow.get("steps", []):
        sid = step.get("step_id") or str(uuid.uuid4())
        s_uri = BASE[f"Step/{sid}"]
        g.add((s_uri, RDF.type, BASE.WorkflowStep))
        g.add((s_uri, DCTERMS.identifier, Literal(sid)))
        g.add((s_uri, BASE.stepIndex, Literal(int(step.get("index", 0)), datatype=XSD.integer)))
        g.add((wf_uri, BASE.hasStep, s_uri))

        m = step.get("method", {})
        mid = m.get("method_id") or "unknown"
        m_uri = BASE[f"Method/{mid}"]
        g.add((m_uri, RDF.type, BASE.Method))
        g.add((m_uri, DCTERMS.identifier, Literal(mid)))
        if m.get("method_name"):
            g.add((m_uri, RDFS.label, Literal(m.get("method_name"))))
        if m.get("doi_or_url"):
            g.add((m_uri, DCTERMS.source, Literal(m.get("doi_or_url"))))
        if m.get("method_family"):
            g.add((m_uri, BASE.methodFamily, Literal(m.get("method_family"))))

        g.add((s_uri, BASE.usesMethod, m_uri))

        # Attach metadata buckets as blank nodes for flexibility
        buckets = step.get("metadata", {})
        for cat, payload in buckets.items():
            b = BNode()
            g.add((s_uri, BASE.hasMetadataBlock, b))
            g.add((b, RDF.type, BASE.MetadataBlock))
            g.add((b, RDFS.label, Literal(cat)))
            if isinstance(payload, dict):
                for k, v in payload.items():
                    if v is None or v == "" or v == []:
                        continue
                    p = BASE[f"field/{k}"]
                    if isinstance(v, list):
                        for item in v:
                            g.add((b, p, Literal(str(item))))
                    else:
                        g.add((b, p, Literal(str(v))))

        # PROV-ish linkage
        g.add((s_uri, PROV.wasAssociatedWith, Literal(workflow.get("operator_name", "") or workflow.get("operator_role", ""))))

    return g


# -----------------------------
# App state init
# -----------------------------
def init_state():
    if "catalog_df" not in st.session_state:
        st.session_state.catalog_df = None
    if "workflow" not in st.session_state:
        st.session_state.workflow = {
            "workflow_id": f"WF-{uuid.uuid4().hex[:8]}",
            "title": "Hydrogen Methods Workflow",
            "created_at": dt.date.today().isoformat(),
            "organization": "",
            "project": "",
            "operator_role": "",
            "operator_name": "",
            "steps": [],
        }
    if "selected_step_idx" not in st.session_state:
        st.session_state.selected_step_idx = None


# -----------------------------
# UI helpers
# -----------------------------
def method_label(row: pd.Series) -> str:
    return f"{row['method_name']}  [{row['method_id']}]  ({row['method_family']})"


def pick_method_ui(df: pd.DataFrame) -> Optional[Dict[str, Any]]:
    fam = st.selectbox("Filter by method family", ["(all)"] + METHOD_FAMILIES, index=0)
    q = st.text_input("Search methods", value="", help="Search in name/ID/description")

    fdf = df.copy()
    if fam != "(all)":
        fdf = fdf[fdf["method_family"] == fam]
    if q.strip():
        qq = q.strip().lower()
        cols = [c for c in ["method_id", "method_name", "description", "doi_or_url", "status"] if c in fdf.columns]
        mask = False
        for c in cols:
            mask = mask | fdf[c].astype(str).str.lower().str.contains(qq, na=False)
        fdf = fdf[mask]

    if fdf.empty:
        st.warning("No methods matched your filter.")
        return None

    # display options
    options = {method_label(r): r for _, r in fdf.iterrows()}
    chosen = st.selectbox("Choose a pre-approved method", options=list(options.keys()))
    row = options[chosen]
    m = row.to_dict()
    # normalize missing fields
    for k in ["doi_or_url", "description", "status"]:
        m.setdefault(k, "")
    return m


def build_step_from_method(method: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "step_id": f"STEP-{uuid.uuid4().hex[:10]}",
        "index": 0,
        "method": {
            "method_id": method.get("method_id", ""),
            "method_name": method.get("method_name", ""),
            "method_family": method.get("method_family", ""),
            "doi_or_url": method.get("doi_or_url", ""),
            "description": method.get("description", ""),
            "status": method.get("status", ""),
        },
        "metadata": {cat: {} for cat in CATEGORIES},
        "extension": {},
    }


# -----------------------------
# Main app
# -----------------------------
def main():
    st.set_page_config(page_title="Hydrogen Methods Metadata Platform", layout="wide")
    ensure_dirs()
    bootstrap_default_catalog()
    bootstrap_default_schemas()
    init_state()

    core_schema, ext_comp, ext_exp, ext_man = load_all_schemas()

    st.title("Hydrogen Methods Metadata Platform")
    st.caption("Template-driven • Pre-approved methods • Multi-method workflows • FAIR exports (JSON + RDF)")

    # Sidebar: catalog load + schema management
    with st.sidebar:
        st.subheader("Catalog")
        uploaded = st.file_uploader("Upload method catalog (CSV or XLSX)", type=["csv", "xlsx", "xls"])
        if uploaded:
            try:
                df = parse_uploaded_catalog(uploaded)
                st.session_state.catalog_df = df
                st.success(f"Loaded uploaded catalog with {len(df)} methods.")
            except Exception as e:
                st.error(f"Failed to parse uploaded catalog: {e}")

        if st.session_state.catalog_df is None:
            try:
                st.session_state.catalog_df = load_catalog_from_csv(CATALOG_PATH)
            except Exception as e:
                st.error(f"Could not load default catalog: {e}")
                st.stop()

        st.markdown("---")
        st.subheader("Schema tools")
        if st.button("Open schema editor"):
            st.session_state.show_schema_editor = True
        st.markdown("---")
        st.subheader("Workflow actions")
        if st.button("New workflow (reset)"):
            st.session_state.workflow = {
                "workflow_id": f"WF-{uuid.uuid4().hex[:8]}",
                "title": "Hydrogen Methods Workflow",
                "created_at": dt.date.today().isoformat(),
                "organization": "",
                "project": "",
                "operator_role": "",
                "operator_name": "",
                "steps": [],
            }
            st.session_state.selected_step_idx = None
            st.rerun()

        wf_json_upload = st.file_uploader("Load workflow JSON", type=["json"], key="wf_load")
        if wf_json_upload:
            try:
                wf = json.load(wf_json_upload)
                if "steps" in wf and "workflow_id" in wf:
                    st.session_state.workflow = wf
                    st.session_state.selected_step_idx = 0 if wf.get("steps") else None
                    st.success("Workflow loaded.")
                    st.rerun()
                else:
                    st.error("Invalid workflow JSON structure.")
            except Exception as e:
                st.error(f"Failed to load workflow: {e}")

    df = st.session_state.catalog_df
    wf = st.session_state.workflow

    # Schema editor panel
    if st.session_state.get("show_schema_editor"):
        st.markdown("## Schema editor (advanced)")
        st.info(
            "You can edit the core schema and extension schemas here. "
            "For per-method overrides, place a JSON file in config/method_overrides/<METHOD_ID>.json"
        )
        colA, colB = st.columns(2)
        with colA:
            st.markdown("### Core schema")
            core_txt = st.text_area("schema_core.json", value=json.dumps(core_schema, indent=2), height=420)
            if st.button("Save core schema"):
                try:
                    obj = json.loads(core_txt)
                    write_json(CORE_SCHEMA_PATH, obj)
                    st.success("Saved core schema.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Invalid JSON: {e}")

        with colB:
            st.markdown("### Extension schemas")
            tab1, tab2, tab3 = st.tabs(["Computational", "Experimental", "Manufacturing"])
            with tab1:
                t = st.text_area("schema_extension_computational.json", value=json.dumps(ext_comp, indent=2), height=360)
                if st.button("Save computational extension"):
                    try:
                        obj = json.loads(t)
                        write_json(EXT_COMP_PATH, obj)
                        st.success("Saved computational extension.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Invalid JSON: {e}")
            with tab2:
                t = st.text_area("schema_extension_experimental.json", value=json.dumps(ext_exp, indent=2), height=360)
                if st.button("Save experimental extension"):
                    try:
                        obj = json.loads(t)
                        write_json(EXT_EXP_PATH, obj)
                        st.success("Saved experimental extension.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Invalid JSON: {e}")
            with tab3:
                t = st.text_area("schema_extension_manufacturing.json", value=json.dumps(ext_man, indent=2), height=360)
                if st.button("Save manufacturing extension"):
                    try:
                        obj = json.loads(t)
                        write_json(EXT_MAN_PATH, obj)
                        st.success("Saved manufacturing extension.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Invalid JSON: {e}")

        st.markdown("---")
        if st.button("Close schema editor"):
            st.session_state.show_schema_editor = False
            st.rerun()

    # Workflow header
    st.markdown("## Workflow metadata")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        wf["title"] = st.text_input("Workflow title", wf.get("title", ""))
    with c2:
        wf["workflow_id"] = st.text_input("Workflow ID", wf.get("workflow_id", ""), disabled=True)
    with c3:
        wf["organization"] = st.text_input("Organization / lab", wf.get("organization", ""))
    with c4:
        wf["project"] = st.text_input("Project / program", wf.get("project", ""))

    c5, c6 = st.columns(2)
    with c5:
        wf["operator_role"] = st.selectbox(
            "Operator role (default for workflow)",
            ["", "researcher", "technician", "engineer", "student", "automation", "other"],
            index=0 if wf.get("operator_role", "") == "" else ["", "researcher", "technician", "engineer", "student", "automation", "other"].index(wf["operator_role"])
        )
    with c6:
        wf["operator_name"] = st.text_input("Operator name (optional)", wf.get("operator_name", ""))

    st.markdown("---")

    # Step builder
    st.markdown("## Workflow steps (multiple methods in sequence)")
    left, right = st.columns([1, 2], gap="large")

    with left:
        st.markdown("### Add a method as a step")
        method = pick_method_ui(df)
        if method and st.button("? Add step", type="primary"):
            step = build_step_from_method(method)
            wf["steps"].append(step)
            # reindex
            for i, s in enumerate(wf["steps"], start=1):
                s["index"] = i
            st.session_state.selected_step_idx = len(wf["steps"]) - 1
            st.rerun()

        st.markdown("---")
        st.markdown("### Steps list")
        if not wf["steps"]:
            st.info("No steps yet. Add at least one method.")
        else:
            labels = []
            for i, s in enumerate(wf["steps"]):
                m = s["method"]
                labels.append(f"{i+1}. {m.get('method_name','')} [{m.get('method_id','')}]")
            chosen = st.radio("Select step", options=list(range(len(labels))), format_func=lambda i: labels[i])
            st.session_state.selected_step_idx = chosen

            b1, b2, b3 = st.columns(3)
            with b1:
                if st.button("?? Move up") and chosen > 0:
                    wf["steps"][chosen-1], wf["steps"][chosen] = wf["steps"][chosen], wf["steps"][chosen-1]
                    for i, s in enumerate(wf["steps"], start=1):
                        s["index"] = i
                    st.session_state.selected_step_idx = chosen - 1
                    st.rerun()
            with b2:
                if st.button("?? Move down") and chosen < len(wf["steps"]) - 1:
                    wf["steps"][chosen+1], wf["steps"][chosen] = wf["steps"][chosen], wf["steps"][chosen+1]
                    for i, s in enumerate(wf["steps"], start=1):
                        s["index"] = i
                    st.session_state.selected_step_idx = chosen + 1
                    st.rerun()
            with b3:
                if st.button("??? Delete step"):
                    wf["steps"].pop(chosen)
                    for i, s in enumerate(wf["steps"], start=1):
                        s["index"] = i
                    st.session_state.selected_step_idx = 0 if wf["steps"] else None
                    st.rerun()

    with right:
        st.markdown("### Fill metadata for the selected step")
        if st.session_state.selected_step_idx is None or not wf["steps"]:
            st.info("Select a step to fill its metadata.")
        else:
            step = wf["steps"][st.session_state.selected_step_idx]
            m = step["method"]
            st.markdown(
                f"**Step {step['index']} — {m.get('method_name','')}**  \n"
                f"`{m.get('method_id','')}` • family: `{m.get('method_family','')}` • status: `{m.get('status','')}`"
            )
            if m.get("description"):
                st.caption(m["description"])
            if m.get("doi_or_url"):
                st.caption(f"Reference: {m['doi_or_url']}")

            # If method override schema exists, merge/add fields under categories or override extension
            override = load_method_override(m.get("method_id", ""))

            tabs = st.tabs([c.split(". ", 1)[1] for c in CATEGORIES])

            # Core categories form
            for cat, tab in zip(CATEGORIES, tabs):
                with tab:
                    fields = core_schema["categories"].get(cat, [])
                    # auto-fill some keys from method/workflow into category 1+2 (but still editable if you want)
                    existing = step["metadata"].get(cat, {})

                    # prefill logic
                    if cat == "1. Method identity":
                        existing.setdefault("method_name", m.get("method_name", ""))
                        existing.setdefault("method_id", m.get("method_id", ""))
                        existing.setdefault("method_family", m.get("method_family", ""))
                        existing.setdefault("doi_or_url", m.get("doi_or_url", ""))
                        existing.setdefault("status", m.get("status", ""))

                    if cat == "2. Provenance and administrative":
                        existing.setdefault("workflow_id", wf.get("workflow_id", ""))
                        existing.setdefault("project", wf.get("project", ""))
                        existing.setdefault("organization", wf.get("organization", ""))
                        existing.setdefault("operator_role", wf.get("operator_role", ""))
                        existing.setdefault("operator_name", wf.get("operator_name", ""))
                        existing.setdefault("date_start", wf.get("created_at", dt.date.today().isoformat()))

                    # apply override additions per category if present
                    if override and isinstance(override.get("categories", {}).get(cat), list):
                        # naive merge (append) - you can refine to override by key
                        fields = fields + override["categories"][cat]

                    key_prefix = f"step{step['step_id']}__{cat}"

                    # render
                    for f in fields:
                        val = existing.get(f["key"])
                        render_field(f, key_prefix, val)

                    # gather back values
                    updated = gather_rendered_values(fields, key_prefix)
                    step["metadata"][cat] = updated

            st.markdown("---")

            # Method-specific extension
            st.markdown("### Method-specific extension (family template)")
            fam = m.get("method_family", "")
            if fam == "computational":
                ext = ext_comp
            elif fam == "experimental_characterization":
                ext = ext_exp
            elif fam == "manufacturing_synthesis":
                ext = ext_man
            else:
                ext = {"fields": []}

            ext_fields = ext.get("fields", [])
            # allow method override to add/replace extension fields
            if override and isinstance(override.get("extension_fields"), list):
                ext_fields = ext_fields + override["extension_fields"]

            ext_key_prefix = f"step{step['step_id']}__extension"
            existing_ext = step.get("extension", {})

            with st.expander("Open extension fields", expanded=True):
                for f in ext_fields:
                    val = existing_ext.get(f["key"])
                    render_field(f, ext_key_prefix, val)
                updated_ext = gather_rendered_values(ext_fields, ext_key_prefix)
                step["extension"] = updated_ext

            # Validation summary
            st.markdown("---")
            if st.button("? Validate step"):
                missing_all = []
                for cat in CATEGORIES:
                    fields = core_schema["categories"].get(cat, [])
                    # include override category fields if any
                    if override and isinstance(override.get("categories", {}).get(cat), list):
                        fields = fields + override["categories"][cat]
                    vals = step["metadata"].get(cat, {})
                    missing = validate_required(fields, vals)
                    if missing:
                        missing_all.append((cat, missing))

                # extension required fields
                miss_ext = validate_required(ext_fields, step.get("extension", {}))

                if not missing_all and not miss_ext:
                    st.success("Step conforms to required fields.")
                else:
                    st.error("Missing required fields.")
                    if missing_all:
                        for cat, miss in missing_all:
                            st.write(f"**{cat}**: {', '.join(miss)}")
                    if miss_ext:
                        st.write(f"**Extension**: {', '.join(miss_ext)}")

    # Export
    st.markdown("---")
    st.markdown("## Export (FAIR-ready)")
    colx, coly, colz = st.columns([1, 1, 1])

    with colx:
        if st.button("?? Export workflow JSON"):
            path = export_workflow_json(wf)
            st.success(f"Saved: {path}")
            st.code(path)

    with coly:
        base_iri = st.text_input("Base IRI for RDF export", value=core_schema.get("base_iri", DEFAULT_BASE_IRI))
        if st.button("?? Export RDF (Turtle + JSON-LD)"):
            g = workflow_to_rdf(wf, base_iri)
            ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            wf_id = wf.get("workflow_id", "wf")

            ttl_path = os.path.join(EXPORT_DIR, f"workflow_{wf_id}_{ts}.ttl")
            jsonld_path = os.path.join(EXPORT_DIR, f"workflow_{wf_id}_{ts}.jsonld")

            g.serialize(destination=ttl_path, format="turtle")
            g.serialize(destination=jsonld_path, format="json-ld", indent=2)

            st.success("RDF exported.")
            st.code(ttl_path)
            st.code(jsonld_path)

    with colz:
        st.markdown("### Quick health check")
        st.metric("Methods in catalog", len(df))
        st.metric("Steps in workflow", len(wf.get("steps", [])))
        filled = 0
        total = 0
        for s in wf.get("steps", []):
            for cat in CATEGORIES:
                total += 1
                payload = s.get("metadata", {}).get(cat, {})
                if any(v not in [None, "", [], {}] for v in payload.values()):
                    filled += 1
        st.metric("Filled metadata blocks", f"{filled}/{total}" if total else "0/0")


if __name__ == "__main__":
    main()
