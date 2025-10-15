import os, io, pandas as pd, numpy as np
from typing import Dict, Any
from .storage import job_paths, write_json

def read_any(path: str) -> pd.DataFrame:
    low = path.lower()
    if low.endswith(".csv"):
        return pd.read_csv(path)
    if low.endswith(".tsv"):
        return pd.read_csv(path, sep="\t")
    if low.endswith(".xlsx") or low.endswith(".xls"):
        return pd.read_excel(path)
    if low.endswith(".json"):
        try:
            return pd.read_json(path, lines=True)
        except ValueError:
            return pd.read_json(path)  # array/records
    raise ValueError(f"Unsupported file type for {path}")

def infer_schema(df: pd.DataFrame) -> Dict[str, Any]:
    dtype_map = {
        "int64": "integer",
        "int32": "integer",
        "float64": "number",
        "float32": "number",
        "bool": "boolean",
        "object": "string",
        "string": "string",
        "datetime64[ns]": "string",  # ISO datetime
    }
    props = {}
    for col in df.columns:
        dt = str(df[col].dtype)
        kind = dtype_map.get(dt, "string")
        nullable = df[col].isna().any()
        props[col] = {"type": kind, "nullable": bool(nullable)}
    return {"type": "object", "properties": props}

def basic_summary(df: pd.DataFrame) -> Dict[str, Any]:
    summary = {}
    summary["rows"] = int(df.shape[0])
    summary["cols"] = int(df.shape[1])
    miss = df.isna().sum().to_dict()
    summary["missing_counts"] = {k: int(v) for k, v in miss.items()}
    num_desc = df.select_dtypes(include=[np.number]).describe().to_dict()
    summary["numeric_describe"] = {k: {m: float(v) for m, v in stats.items()} for k, stats in num_desc.items()}
    return summary

def propose_plan(df: pd.DataFrame) -> Dict[str, Any]:
    steps = []
    steps.append({"name":"coerce_types","description":"Coerce numerics/dates where possible"})
    if any(df.select_dtypes(include=["object","string"]).columns):
        steps.append({"name":"trim_strings","description":"Trim surrounding whitespace in text fields"})
    steps.append({"name":"parse_dates","description":"Try parsing columns that look like dates (YYYY-MM-DD, etc.)"})
    if df.isna().any().any():
        steps.append({"name":"fill_missing","description":"Fill missing numeric with median; strings with empty; dates forward-fill"})
    if len(df.select_dtypes(include=[np.number]).columns) > 0:
        steps.append({"name":"flag_outliers","description":"Flag z-score > 3 as outliers"})
    return steps

def transform(df: pd.DataFrame, accepted: list, params: Dict[str, Any]) -> pd.DataFrame:
    out = df.copy()

    if "coerce_types" in accepted:
        for col in out.columns:
            # Try numeric
            if out[col].dtype == object:
                try:
                    out[col] = pd.to_numeric(out[col])
                    continue
                except Exception:
                    pass
            # Try date
            if out[col].dtype == object:
                try:
                    parsed = pd.to_datetime(out[col], errors="raise", infer_datetime_format=True)
                    # Only accept if not too many NaT
                    if parsed.notna().mean() > 0.7:
                        out[col] = parsed
                except Exception:
                    pass

    if "trim_strings" in accepted:
        for col in out.select_dtypes(include=["object","string"]).columns:
            out[col] = out[col].astype("string").str.strip()

    if "parse_dates" in accepted:
        for col in out.columns:
            if out[col].dtype == object:
                try:
                    parsed = pd.to_datetime(out[col], errors="raise", infer_datetime_format=True)
                    if parsed.notna().mean() > 0.7:
                        out[col] = parsed
                except Exception:
                    pass

    if "fill_missing" in accepted:
        for col in out.columns:
            if out[col].dtype.kind in "if":
                out[col] = out[col].fillna(out[col].median())
            elif "datetime64" in str(out[col].dtype):
                out[col] = out[col].fillna(method="ffill")
            else:
                out[col] = out[col].fillna("")
    
    if "flag_outliers" in accepted:
        for col in out.select_dtypes(include=[np.number]).columns:
            z = (out[col] - out[col].mean()) / (out[col].std(ddof=0) if out[col].std(ddof=0) != 0 else 1)
            out[f"{col}__outlier"] = (z.abs() > 3).astype(int)

    return out
