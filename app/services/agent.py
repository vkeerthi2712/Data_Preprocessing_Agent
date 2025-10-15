from typing import Dict, Any, List
import pandas as pd
import numpy as np
import json
import logging
from collections import defaultdict
import warnings 
from pandas.errors import SettingWithCopyWarning 

logger = logging.getLogger(__name__)

# Suppress the warning that pandas often raises during chained assignments in .loc operations
warnings.filterwarnings('ignore', category=SettingWithCopyWarning) 

# --- Helper Functions (Internal to Agent) ---

def explain_step(name: str) -> str:
    """Provides a human-readable explanation for a transformation step."""
    explanations = {
        "trim_strings": "Trims leading and trailing whitespace from all text entries.",
        "handle_na_strings": "Converts various non-standard missing value indicators (like '?', '>Curve', 'NAN') into the standard numerical NaN representation.",
        "harmonize_mixed_data": "Standardizes inconsistent categorical entries (e.g., 'Yes' to '1', 'Low' to '1') to prepare for numeric analysis.",
        "coerce_types": "Infers and applies the most appropriate data type (e.g., converting object columns containing only numbers to float/int).",
        "parse_dates": "Attempts to convert relevant object columns into a standard datetime format.",
        "standardize_case": "Converts text entries to title case or a consistent format for standardization.",
        "impute_missing_median": "Fills missing numerical values with the median of the column. This is used when the data is not normally distributed or has outliers.",
        "impute_missing_mode": "Fills missing categorical or numerical values with the mode (most frequent value) of the column."
    }
    return explanations.get(name, f"Applies transformation: {name}.")

def analyze_data(df: pd.DataFrame) -> Dict[str, Any]:
    """Provides an initial analysis of the DataFrame."""
    # Ensure all numerical counts are native Python ints for JSON serialization safety
    summary = {
        "initial_summary": {
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "missing_values_count": int(df.isnull().sum().sum()),
        },
        "schema_before": {},
        "missing_details": defaultdict(int),
        "unique_details": defaultdict(int)
    }

    for col in df.columns:
        dtype = str(df[col].dtype)
        summary["schema_before"][col] = dtype
        
        # Missing values
        missing_count = df[col].isnull().sum()
        if missing_count > 0:
            # Already casting to int here, which is good
            summary["missing_details"][col] = int(missing_count)
            
        # Unique values (for categorical analysis)
        if dtype == 'object' or df[col].nunique() < 20:
            summary["unique_details"][col] = df[col].nunique()

    return dict(summary)


def propose_advanced_plan(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Generates a suggested list of transformation steps based on initial data analysis."""
    steps = []
    
    def create_step(name: str, params: Dict[str, Any], reason: str):
        return {"name": name, "params": params, "reason": reason, "description": explain_step(name)}

    # --- Initial Universal Cleaning Steps (Order is CRUCIAL) ---
    steps.append(create_step("trim_strings", {"scope": "all_text_columns"}, "Remove leading/trailing whitespace to standardize text."))
    
    # Updated na_values to handle values found in the Beedi worker data
    steps.append(create_step("handle_na_strings", {"scope": "all_text_columns", "na_values": ["N/A", "NA", "", "--", "NULL", "none", "NAN", ">=100", ">Curve", "?"]}, "Convert custom NA strings and '?' to standard NaN."))
    
    steps.append(create_step("harmonize_mixed_data", {"scope": "all_object_columns"}, "Standardize common text categories to numeric values (e.g., 'Yes' to 1)."))
    
    # COERCE TYPES is crucial for turning the numeric-looking strings into actual numeric types
    steps.append(create_step("coerce_types", {"scope": "all_columns"}, "Infer and apply correct types (numeric/object/bool) after cleaning NA strings."))
    
    # Specifically target the NAME column for standardization
    if 'NAME' in df.columns:
        steps.append(create_step("standardize_case", {"columns": ["NAME"]}, "Standardize text case (e.g., Title Case) for consistency in the NAME column."))

    # --- Imputation Steps ---
    
    # Identify numeric columns for imputation (must be float/int dtype)
    numeric_cols = [col for col in df.columns if pd.api.types.is_numeric_dtype(df[col])]
    
    # Identify columns that need imputation 
    imputation_candidates = [col for col in numeric_cols if df[col].isnull().any()]
    
    if imputation_candidates:
        # Median is generally robust for hormone/thyroid levels which might have outliers.
        steps.append(create_step("impute_missing_median", {"columns": imputation_candidates}, "Fill missing numeric data using the column median to account for potential outliers in lab results."))

    # If any non-numeric columns (like NAME after standardization) still have missing values, impute mode.
    object_cols_with_na = [col for col in df.columns if df[col].dtype == 'object' and df[col].isnull().any()]
    if object_cols_with_na:
        steps.append(create_step("impute_missing_mode", {"columns": object_cols_with_na}, "Fill missing categorical data using the column mode (most frequent value)."))

    return steps


# --- Public Functions (Used by processor.py) ---

def build_plan(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Main function to analyze and propose a plan. 
    Includes defensive try/except to handle unexpected errors during analysis.
    """
    try:
        analysis = analyze_data(df)
        suggested_steps = propose_advanced_plan(df)
        
        return {
            "summary": analysis["initial_summary"],
            "schema_before": analysis["schema_before"],
            "suggested_steps": suggested_steps
        }
    except Exception as e:
        logger.error(f"FATAL ERROR during plan building: {e}", exc_info=True)
        # Return a safe, minimal plan to prevent service crash, ensuring counts are native Python ints
        summary_rows = int(len(df))
        summary_cols = int(len(df.columns))
        summary_missing = int(df.isnull().sum().sum())
        
        return {
            "summary": {"rows": summary_rows, "columns": summary_cols, "missing_values_count": summary_missing},
            "schema_before": {col: str(df[col].dtype) for col in df.columns},
            "suggested_steps": [
                {"name": "trim_strings", "params": {"scope": "all_text_columns"}, "reason": "System fallback due to error in full analysis. Basic string cleanup.", "description": explain_step("trim_strings")},
                {"name": "handle_na_strings", "params": {"scope": "all_text_columns", "na_values": ["N/A", "NA", "", "--", "NULL", "none", "NAN", ">=100", ">Curve", "?"]}, "reason": "System fallback due to error in full analysis. Basic NA cleanup.", "description": explain_step("handle_na_strings")},
                {"name": "coerce_types", "params": {"scope": "all_columns"}, "reason": "System fallback due to error in full analysis. Attempting to fix types.", "description": explain_step("coerce_types")}
            ]
        }

def _apply_single_step(df: pd.DataFrame, step: Dict[str, Any]) -> pd.DataFrame:
    """Applies a single transformation step to the DataFrame."""
    name = step["name"]
    params = step.get("params", {})
    
    HIGH_LOW_MAP = {'high': 3, 'medium': 2, 'low': 1, 'severe': 3, 'moderate': 2, 'minor': 1}
    YES_NO_MAP = {'yes': 1, 'no': 0, 'true': 1, 'false': 0, 'y': 1, 'n': 0}

    # --- 1. TRIM STRINGS ---
    if name == "trim_strings":
        for col in df.select_dtypes(include=['object']).columns:
            df.loc[:, col] = df[col].astype(str).str.strip()

    # --- 2. HANDLE NA STRINGS ---
    elif name == "handle_na_strings":
        na_values = params.get("na_values", []) 
        
        # FIX: Exclude the 'NAME' column from the aggressive NA string replacement
        object_cols = [col for col in df.select_dtypes(include=['object']).columns if col != 'NAME']
        
        for col in object_cols:
            # Replace case-insensitive matches of NA strings with NaN
            # Use .replace with a list of lowercase NA values
            df.loc[:, col] = df[col].astype(str).str.lower().replace([v.lower() for v in na_values], np.nan)

    # --- 3. HARMONIZE MIXED DATA (Categorical to Numeric) ---
    elif name == "harmonize_mixed_data":
        for col in df.select_dtypes(include=['object']).columns:
            if df[col].nunique() < 50:
                temp_series = df[col].astype(str).str.lower().str.strip()
                if any(val in temp_series.values for val in HIGH_LOW_MAP.keys()):
                    df.loc[:, col] = temp_series.replace(HIGH_LOW_MAP)
                elif any(val in temp_series.values for val in YES_NO_MAP.keys()):
                    df.loc[:, col] = temp_series.replace(YES_NO_MAP)
            
    # --- 4. COERCE TYPES (Type enforcement - NON-DESTRUCTIVE) ---
    elif name == "coerce_types":
        for col in df.columns:
            # 1. Aggressive Type Coercion (Attempt to make object columns numeric if possible)
            if df[col].dtype == 'object' and col != 'NAME': # CRITICAL FIX: Exclude NAME column from to_numeric
                df.loc[:, col] = pd.to_numeric(df[col], errors='coerce') 
            
            # 2. Re-infer types for all columns (This is where non-numeric columns like NAME revert to object)
            df.loc[:, col] = df[col].infer_objects()

            if pd.api.types.is_numeric_dtype(df[col]):
                # 3. Downcast for memory optimization
                try:
                    df.loc[:, col] = pd.to_numeric(df[col], downcast='integer', errors='ignore')
                    df.loc[:, col] = pd.to_numeric(df[col], downcast='float', errors='ignore')
                except Exception:
                    pass 

    # --- 5. PARSE DATES --- 
    elif name == "parse_dates":
        for col in df.columns:
            # Simple heuristic for date-like objects
            if df[col].dtype == 'object' and df[col].astype(str).str.contains(r'\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}').any():
                df.loc[:, col] = pd.to_datetime(df[col], errors='coerce')

    # --- 6. STANDARDIZE CASE ---
    elif name == "standardize_case":
        # Only standardize case for explicit columns
        for col in params.get("columns", []):
            if col in df.columns and df[col].dtype == 'object':
                 df.loc[:, col] = df[col].astype(str).str.title()
        
    # --- 7. IMPUTE MISSING MEDIAN ---
    elif name == "impute_missing_median":
        for col in params.get("columns", []):
            if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
                median_val = df[col].median()
                if not pd.isna(median_val):
                    df.loc[:, col] = df[col].fillna(median_val)
                    logger.info(f"Imputed column '{col}' with median: {median_val}")
                else:
                    logger.warning(f"Could not calculate median for '{col}'. Skipping imputation.")
            
    # --- 8. IMPUTE MISSING MODE ---
    elif name == "impute_missing_mode":
        for col in params.get("columns", []):
            if col in df.columns:
                mode_val = df[col].mode()
                if not mode_val.empty:
                    # Fill with the first mode value
                    df.loc[:, col] = df[col].fillna(mode_val.iloc[0]) 
                    logger.info(f"Imputed column '{col}' with mode: {mode_val.iloc[0]}")
                else:
                    logger.warning(f"Could not calculate mode for '{col}'. Skipping imputation.")

    return df


def apply_transformation_plan(df: pd.DataFrame, plan: List[Dict[str, Any]]) -> pd.DataFrame:
    """Applies a list of transformation steps sequentially."""
    df_transformed = df.copy()
    
    for step in plan:
        try:
            df_transformed = _apply_single_step(df_transformed, step)
        except Exception as e:
            logger.error(f"Error applying step '{step.get('name')}': {e}. Skipping step.")
            
    return df_transformed
