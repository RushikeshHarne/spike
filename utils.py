#!/usr/bin/env python3
"""
Utility functions for pipeline
Logging, validation, and output parsing
"""

import logging
import sys
from pathlib import Path
from typing import List


def setup_logging(level=logging.INFO) -> logging.Logger:
    """Configure logging with detailed format"""
    logging.basicConfig(
        level=level,
        format='%(asctime)s | %(levelname)-8s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('pipeline.log')
        ]
    )
    return logging.getLogger(__name__)


def validate_inputs(protein_path: Path, ligand_input: str) -> None:
    """
    Validate input files exist and have correct format
    
    Args:
        protein_path: Path to protein PDB file
        ligand_input: Path to ligand file or SMILES string
        
    Raises:
        FileNotFoundError: If files don't exist
        ValueError: If file formats are invalid
    """
    logger = logging.getLogger(__name__)
    
    # Check protein
    if not protein_path.exists():
        raise FileNotFoundError(f"Protein file not found: {protein_path}")
    
    if protein_path.suffix.lower() not in ['.pdb']:
        raise ValueError(f"Protein must be PDB format, got: {protein_path.suffix}")
    
    logger.info(f"✓ Protein validated: {protein_path}")
    
    # Check ligand
    if ligand_input.endswith(('.sdf', '.mol', '.mol2')):
        ligand_path = Path(ligand_input)
        if not ligand_path.exists():
            raise FileNotFoundError(f"Ligand file not found: {ligand_path}")
        logger.info(f"✓ Ligand file validated: {ligand_path}")
    else:
        # Assume SMILES
        if len(ligand_input) < 3 or len(ligand_input) > 500:
            raise ValueError(f"Invalid SMILES string length: {len(ligand_input)}")
        logger.info(f"✓ SMILES validated: {ligand_input[:50]}...")


def parse_diffdock_output(output_dir: Path, top_n: int = 5) -> List[Path]:
    """
    Parse DiffDock output directory to find generated poses
    
    Args:
        output_dir: DiffDock output directory
        top_n: Number of top poses to return
        
    Returns:
        List of paths to SDF pose files, sorted by rank
    """
    logger = logging.getLogger(__name__)
    
    # DiffDock typically creates: index0_<complex_name>/rank*.sdf
    poses = []
    
    # Search for SDF files
    for sdf_file in output_dir.rglob("*.sdf"):
        if 'rank' in sdf_file.name:
            poses.append(sdf_file)
    
    if not poses:
        logger.warning("No ranked poses found, searching for any SDF files")
        poses = list(output_dir.rglob("*.sdf"))
    
    # Sort by rank if available
    def extract_rank(path: Path) -> int:
        try:
            name = path.stem
            if 'rank' in name:
                rank_str = name.split('rank')[1].split('_')[0]
                return int(rank_str)
        except:
            pass
        return 999
    
    poses.sort(key=extract_rank)
    
    # Return top N
    result = poses[:top_n]
    
    logger.info(f"Found {len(poses)} poses, returning top {len(result)}")
    for i, pose in enumerate(result):
        logger.info(f"  Pose {i+1}: {pose.name}")
    
    return result


def format_summary_table(results: List[dict]) -> str:
    """
    Format results as ASCII table for terminal display
    
    Args:
        results: List of result dictionaries
        
    Returns:
        Formatted table string
    """
    lines = []
    lines.append("\n" + "=" * 80)
    lines.append(f"{'Pose':<6} {'DiffDock Conf':<15} {'Vina Affinity':<20} {'Status':<20}")
    lines.append("-" * 80)
    
    for r in results:
        pose = r.get('pose_index', '?')
        conf = r.get('diffdock_confidence', 'N/A')
        affinity = r.get('vina_affinity_kcal_mol', 'N/A')
        status = 'ERROR' if 'error' in r else 'SUCCESS'
        
        conf_str = f"{conf:.3f}" if isinstance(conf, (int, float)) else str(conf)
        aff_str = f"{affinity:.2f} kcal/mol" if isinstance(affinity, (int, float)) else str(affinity)
        
        lines.append(f"{pose:<6} {conf_str:<15} {aff_str:<20} {status:<20}")
    
    lines.append("=" * 80)
    
    return "\n".join(lines)
