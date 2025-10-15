from typing import Dict, Any, List
import pandas as pd
import numpy as np 
import logging
import os
from concurrent.futures import ThreadPoolExecutor
import warnings 
from pandas.errors import SettingWithCopyWarning 

# Import services from parent directories
from ..services.storage import job_paths, write_json
from ..services import agent as agent_svc
from ..services import storage as storage_svc

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# Suppress the warning that pandas often raises during chained assignments in .loc operations
warnings.filterwarnings('ignore', category=SettingWithCopyWarning) 

executor = ThreadPoolExecutor(max_workers=4)

def _sanitize_column_name(name: str) -> str:
    """Sanitizes a column name for safe use in downstream systems by replacing 
    special characters and spaces with underscores.
    """
    # 1. Replace parentheses, forward slashes, and question marks with spaces or remove them
    name = name.replace("(", " ").replace(")", " ")
    name = name.replace("/", "_").replace("?", "") 
    
    # 2. Replace internal non-alphanumeric/non-space characters with underscores
    sanitized_name = ""
    for char in name:
        if char.isalnum() or char in (' ', '_'):
            sanitized_name += char
        else:
            sanitized_name += '_'
            
    # 3. Collapse multiple spaces/underscores and clean up edges
    sanitized_name = ' '.join(sanitized_name.split()) # Collapse multiple spaces
    sanitized_name = sanitized_name.replace(' ', '_') # Convert remaining spaces to underscores
    
    # 4. Remove leading/trailing underscores and return uppercase
    return sanitized_name.strip('_')


def infer_header_rows_and_combine(df_raw: pd.DataFrame, max_rows_to_check: int = 5) -> pd.DataFrame:
    """
    Infers the exact number of header rows, combines ALL header rows into a 
    single, unique header, preserving the original complex names.
    """
    if df_raw.empty:
        return df_raw

    data_start_row_index = -1
    
    # 1. Find the Data Start Marker (Value <= 1 in the first column)
    for i in range(min(len(df_raw), max_rows_to_check)):
        try:
            # Check for numeric values <= 1 to indicate data start (S.no column usually starts 1, 2, 3...)
            val = df_raw.iloc[i, 0]
            if pd.to_numeric(val, errors='coerce') is not None and pd.to_numeric(val, errors='coerce') <= 1:
                data_start_row_index = i
                break
        except Exception:
            continue

    # Determine header/data rows
    if data_start_row_index <= 0:
        # Fallback heuristic
        header_rows_count = 1
        data_start_index = 1
        logger.warning("Header heuristic failed to find clear data start (<= 1). Defaulting to 1 header row.")
        
        if data_start_row_index == 0:
             header_rows_count = 0
             data_start_index = 0
             logger.warning("First row appears to be data. Treating as no initial header.")
             
    else:
        header_rows_count = data_start_row_index
        data_start_index = data_start_row_index
        logger.info(f"Inferred {header_rows_count} header rows. Data starts at row index {data_start_row_index}.")
    
    
    # 2. Combine Header Rows (ROBUST MERGING)
    if header_rows_count > 0:
        # Determine the effective width of the data slice based on non-NaN header cells
        header_df = df_raw.iloc[:header_rows_count].copy()
        
        # Find the index of the last column that has non-NaN in ANY header row
        relevant_cols_idx = header_df.dropna(axis=1, how='all').columns.tolist()
        effective_width = df_raw.shape[1]
        
        if relevant_cols_idx:
            # Get the index of the last relevant column and add 1 for slicing
            effective_width = df_raw.columns.get_loc(relevant_cols_idx[-1]) + 1
        
        # Slice header_df to the effective width to ensure we only process relevant columns
        header_df = header_df.iloc[:, :effective_width].copy() # This is the original header data slice

        # New: Create a temporary DataFrame for context filling (ffill across columns)
        # This will be used to correctly get the prefixes (like 'Thyroid Profile') that span multiple columns.
        header_df_filled_context = header_df.copy()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=FutureWarning)
            # ONLY use forward fill across columns (axis=1) to propagate spanning headers. 
            # Avoid bfill which causes backward contamination of specific metrics (like T3/T4) into S.no/NAME columns.
            header_df_filled_context = header_df_filled_context.fillna(method='ffill', axis=1)

        combined_column_names = []
        for col_idx in range(len(header_df.columns)):
            primary_name = None
            prefixes = []
            primary_row_idx = -1
            
            # 1. Find the Primary Name (the non-empty value in the lowest header row - the "latest" name)
            # Use the original, non-filled 'header_df' to ensure we only pick explicit metric names as primary.
            for row_idx in range(header_rows_count - 1, -1, -1): # Iterate bottom-up
                cell_value = str(header_df.iloc[row_idx, col_idx]).strip() # Use header_df (original)
                
                # Exclude obvious junk/metadata
                if cell_value and cell_value.lower() not in ["nan", "none", "unnamed: 0", "unnamed", "genetic and hormonal studies on women beedi rollers in rural population"]: 
                    primary_name = cell_value
                    primary_row_idx = row_idx
                    break
            
            if primary_name is None:
                combined_name = f"Unnamed_Col_{col_idx+1}"
            else:
                # 2. Collect Prefixes from rows above the Primary Name
                # Use the 'header_df_filled_context' for prefix extraction to capture spanning headers.
                for row_idx in range(primary_row_idx): # Iterate from top (row 0) up to the primary row
                    # Use the filled value
                    cell_value = str(header_df_filled_context.iloc[row_idx, col_idx]).strip()
                    
                    # Exclude junk and ensure the prefix is not the same as the primary name
                    if cell_value and cell_value != primary_name and cell_value.lower() not in ["nan", "none", "unnamed: 0", "unnamed", "genetic and hormonal studies on women beedi rollers in rural population"]:
                        prefixes.append(cell_value)
                
                # 3. Combine unique parts: Prefixes (Context) + Primary Name (Specifics)
                
                # Use a set for unique parts while maintaining order from top to bottom
                unique_parts = []
                # Add prefixes
                for part in prefixes:
                    if part not in unique_parts: unique_parts.append(part)
                # Add the primary (latest/most specific) name
                if primary_name not in unique_parts: unique_parts.append(primary_name)
                
                combined_name = " ".join(unique_parts).strip()
            
            # Final cleaning of whitespace
            combined_name = combined_name.replace(" (", "(").replace("  ", " ").strip()
            
            combined_column_names.append(combined_name)
        
        # Final Uniqueness Check
        final_cleaned_names = []
        counts = {}
        for name in combined_column_names:
            base_name = name.strip() 
            
            if base_name in counts:
                counts[base_name] += 1
                final_cleaned_names.append(f"{base_name}_{counts[base_name]}")
            else:
                counts[base_name] = 1
                final_cleaned_names.append(name.strip()) 
                
        # CRITICAL FIX: Ensure the final list of column names is explicitly plain Python strings
        final_cleaned_names_str = [str(name) for name in final_cleaned_names]

        # New: Sanitize column names before assigning
        sanitized_names = [_sanitize_column_name(name) for name in final_cleaned_names_str]

        # 4. Assign the combined headers to the data starting from the inferred index, 
        # and explicitly slice columns to match the cleaned header width (len(sanitized_names)).
        # This is the most crucial step for fixing the 'is not in list' error.
        df_data = df_raw.iloc[data_start_index:, :len(sanitized_names)].reset_index(drop=True)
        
        # Ensure we have data columns before assigning names
        if df_data.empty or len(df_data.columns) == 0:
            logger.warning("Data slice resulted in an empty DataFrame or zero columns. Returning empty DataFrame.")
            return pd.DataFrame(columns=sanitized_names) 
        
        # Assign sanitized columns
        df_data.columns = sanitized_names

        # --- New Data Type Coercion Step to Fix 500 Error in Agent Planning ---
        # Exclude identity columns from mandatory numeric coercion
        EXCLUDE_COLS = ['NAME', 'S_no'] 

        for col in df_data.columns:
            if col not in EXCLUDE_COLS:
                try:
                    # Force conversion to numeric, turning any errors (non-numeric strings) into NaN
                    df_data[col] = pd.to_numeric(df_data[col], errors='coerce')
                except Exception as e:
                    logger.warning(f"Failed to coerce column '{col}' to numeric: {e}")
        # ------------------------------------------------------------------------

        # CRITICAL FIX: Ensure the returned DataFrame is a clean copy 
        # to prevent issues with chained assignments (SettingWithCopyError/views)
        df_data_final = df_data.copy()

        # NOTE: Removed hardcoded checks for 'S.no' and 'NAME' as requested by user.

        logger.info(f"Final columns successfully assigned: {df_data_final.columns.tolist()}")

        return df_data_final

    else:
        # Case: Data starts at row 0 (no explicit header found). (Fallback logic)
        df_data = df_raw.copy()
        if len(df_data) > 0:
            new_header = df_data.iloc[0] 
            df_data = df_data[1:].reset_index(drop=True) 
            
            cleaned_promoted_names = [str(name).strip() for name in new_header.tolist()]
            
            final_names = []
            counts = {}
            for name in cleaned_promoted_names:
                base_name = name
                if base_name in counts:
                    counts[base_name] += 1
                    final_names.append(f"{base_name}_{counts[base_name]}")
                else:
                    counts[base_name] = 1
                    final_names.append(name)
            
            # Slice the data to the length of the determined headers
            df_data = df_data.iloc[:, :len(final_names)]
            
            # Sanitize names in fallback case too
            sanitized_names = [_sanitize_column_name(name) for name in final_names]
            
            df_data.columns = sanitized_names
            logger.info("Promoted the first data row to be the header and ensured unique names.")

            # --- New Data Type Coercion Step for Fallback ---
            EXCLUDE_COLS = ['NAME', 'S_no'] 

            for col in df_data.columns:
                if col not in EXCLUDE_COLS:
                    try:
                        df_data[col] = pd.to_numeric(df_data[col], errors='coerce')
                    except Exception as e:
                        logger.warning(f"Failed to coerce column '{col}' to numeric in fallback: {e}")
            # -------------------------------------------------

    # Final check for duplicate names
    if not df_data.empty and df_data.columns.duplicated().any():
        duplicate_names = df_data.columns[df_data.columns.duplicated(keep=False)].unique().tolist()
        raise ValueError(f"Duplicate column names still exist after processing: {duplicate_names}")
        
    return df_data.copy() # Also copy here for safety


def convert_and_stage(job_id: str, original_filename: str) -> bool:
    """
    Converts the uploaded file to staged Parquet format. 
    It infers and combines multi-row headers, ensuring uniqueness and correct labeling.
    """
    
    paths = storage_svc.job_paths(job_id)
    upload_path = os.path.join(paths["uploads_dir"], f"{job_id}_{original_filename}")
    staged_path = paths["staged_parquet"]
    file_extension = os.path.splitext(original_filename)[1].lower()
    
    logger.info(f"JOB {job_id}: Attempting to convert {file_extension} from {upload_path} to Parquet...")

    try:
        if file_extension != '.csv':
            logger.error(f"FATAL {job_id}: Unsupported file format: {file_extension}")
            return False

        # 1. Read the raw data without assuming any headers
        df_raw_initial = pd.read_csv(upload_path, low_memory=False, header=None)
        
        if df_raw_initial.empty:
            logger.error(f"FATAL {job_id}: Uploaded CSV file is empty.")
            return False

        # 2. Use the data-driven heuristic to infer and combine headers
        df = infer_header_rows_and_combine(df_raw_initial, max_rows_to_check=5)
        
        # 3. Final staging
        df.to_parquet(staged_path, index=False)
        logger.info(f"JOB {job_id}: Successfully staged data with {len(df.columns)} unique headers at {staged_path}")
        return True

    except Exception as e:
        logger.error(f"FATAL {job_id}: Error during file conversion or header fixing: {e}")
        return False
    
# ----------------------------------------------------------------------
# Public API and Background Task Functions (Orchestration logic)
# ----------------------------------------------------------------------

def _run_preprocessing_task(job_id: str, original_filename: str):
    paths = job_paths(job_id)
    review_path = paths["review_json"]
    staged_path = paths["staged_parquet"]

    if not convert_and_stage(job_id, original_filename):
        error_review_item = {
            "job_id": job_id, "filename": original_filename, "status": "failed",
            "message": "File conversion/header fixing failed.", "created_at": pd.Timestamp.now().isoformat(), "progress": 100
        }
        write_json(review_path, error_review_item)
        return

    try:
        df = pd.read_parquet(staged_path)
    except Exception as e:
        logger.error(f"FATAL {job_id}: Failed to read staged Parquet: {e}")
        error_review_item = {
            "job_id": job_id, "filename": original_filename, "status": "failed", 
            "message": f"Error loading staged Parquet after conversion: {str(e)}",
            "created_at": pd.Timestamp.now().isoformat(), "progress": 100
        }
        write_json(review_path, error_review_item)
        return

    try:
        plan = agent_svc.build_plan(df) 
        
    except Exception as e:
        logger.error(f"FATAL {job_id}: Agent failed to build plan: {e}")
        error_review_item = {
            "job_id": job_id, "filename": original_filename, "status": "failed", 
            "message": f"Agent planning failed: {str(e)}", "created_at": pd.Timestamp.now().isoformat(), "progress": 100
        }
        write_json(review_path, error_review_item)
        return

    review_item = {
        "job_id": job_id, "filename": original_filename, "status": "pending_review",
        "created_at": pd.Timestamp.now().isoformat(), "message": "Agent analysis complete. Ready for schema and plan review.", 
        "schema": plan.get("schema", plan.get("schema_before", {})), 
        "summary": plan.get("summary", plan.get("initial_summary", {})),
        "progress": 100, 
        "suggested_steps": plan.get("suggested_steps", []), 
        "steps_accepted": plan.get("suggested_steps", []), 
        "steps_rejected": [],
    }
    write_json(review_path, review_item)
    logger.info(f"JOB SUCCESS {job_id}: Review file created. Status: pending_review")


def run_preprocessing_job(job_id: str, original_filename: str):
    logger.info(f"SUBMITTING PREPROCESSING JOB TO EXECUTOR: {job_id}")
    executor.submit(_run_preprocessing_task, job_id, original_filename)


def _run_execution_task(job_id: str):
    paths = job_paths(job_id)
    staged_path = paths["staged_parquet"]
    review_path = paths["review_json"]
    
    try:
        final_csv_path = os.path.join(storage_svc.get_results_dir(), f"{job_id}_transformed.csv")
    except Exception as e:
        logger.error(f"FATAL {job_id}: Failed to determine final CSV path: {e}")
        return 

    try:
        review_data = storage_svc.read_json(paths["review_json"])
        execution_steps = review_data.get("steps_accepted", [])
        
        review_data["status"] = "processing"
        review_data["notes"] = f"Executing transformation plan ({len(execution_steps)} steps)."
        write_json(review_path, review_data)
        
        df = pd.read_parquet(staged_path) 
        df_transformed = agent_svc.apply_transformation_plan(df, execution_steps)
        df_transformed.to_csv(final_csv_path, index=False)
        
        review_data = storage_svc.read_json(review_path) 
        review_data["status"] = "completed"
        review_data["notes"] = "Transformation successful. Ready for download."
        review_data["progress"] = 100
        review_data["result_csv_path"] = final_csv_path 
        write_json(review_path, review_data)
        
        logger.info(f"JOB EXECUTION SUCCESS: {job_id} is ready for download. Status: completed.")

    except Exception as e:
        logger.error(f"FATAL ERROR: Execution for Job {job_id} failed with exception: {e}")
        
        try:
            review_data = storage_svc.read_json(review_path)
        except Exception:
            review_data = {"job_id": job_id, "filename": "N/A"} 

        review_data["status"] = "failed"
        review_data["notes"] = f"Plan execution failed: {str(e)}"
        review_data["progress"] = 100
        write_json(review_path, review_data)
        logger.info(f"JOB EXECUTION FAILURE: {job_id} status updated to failed.")


def run_plan_execution(job_id: str):
    logger.info(f"SUBMITTING EXECUTION JOB TO EXECUTOR: {job_id}")
    executor.submit(_run_execution_task, job_id)
