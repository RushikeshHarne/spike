#!/usr/bin/env python3
"""
Bridge Logic: Connects DiffDock output to AutoDock Vina input
Handles centroid calculation, search box generation, and format conversion
"""

import logging
import subprocess
from pathlib import Path
from typing import Tuple

from rdkit import Chem
from rdkit.Chem import AllChem
import numpy as np

logger = logging.getLogger(__name__)


def calculate_centroid(sdf_path: Path) -> Tuple[float, float, float]:
    """
    Calculate 3D geometric center (centroid) of ligand from SDF file
    
    Args:
        sdf_path: Path to SDF file from DiffDock
        
    Returns:
        Tuple of (x, y, z) coordinates
        
    Raises:
        ValueError: If SDF cannot be parsed or has no atoms
    """
    try:
        supplier = Chem.SDMolSupplier(str(sdf_path), removeHs=False)
        mol = next(supplier)
        
        if mol is None:
            raise ValueError(f"Could not parse molecule from {sdf_path}")
        
        conf = mol.GetConformer()
        positions = conf.GetPositions()
        
        if len(positions) == 0:
            raise ValueError(f"No atoms found in {sdf_path}")
        
        centroid = np.mean(positions, axis=0)
        
        logger.info(f"Calculated centroid from {len(positions)} atoms")
        return float(centroid[0]), float(centroid[1]), float(centroid[2])
        
    except Exception as e:
        logger.error(f"Failed to calculate centroid: {str(e)}")
        raise ValueError(f"Centroid calculation failed: {str(e)}")


def generate_vina_config(
    config_path: Path,
    receptor: Path,
    ligand: Path,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    output: Path,
    exhaustiveness: int = 8
) -> None:
    """
    Generate AutoDock Vina configuration file
    
    Args:
        config_path: Where to save config file
        receptor: Path to receptor PDBQT
        ligand: Path to ligand PDBQT
        center: (x, y, z) center of search box
        size: (x, y, z) dimensions of search box in Angstroms
        output: Path for Vina output
        exhaustiveness: Search exhaustiveness (default: 8)
    """
    config_content = f"""receptor = {receptor}
ligand = {ligand}

center_x = {center[0]:.3f}
center_y = {center[1]:.3f}
center_z = {center[2]:.3f}

size_x = {size[0]:.1f}
size_y = {size[1]:.1f}
size_z = {size[2]:.1f}

out = {output}

exhaustiveness = {exhaustiveness}
num_modes = 1
"""
    
    config_path.write_text(config_content)
    logger.info(f"Generated Vina config: {config_path}")


def convert_sdf_to_pdbqt(sdf_path: Path, pdbqt_path: Path) -> None:
    """
    Convert SDF to PDBQT format with proper hydrogen handling
    
    Args:
        sdf_path: Input SDF file
        pdbqt_path: Output PDBQT file
        
    Raises:
        RuntimeError: If conversion fails
    """
    try:
        # Method 1: Try with RDKit + OpenBabel
        logger.info("Converting SDF to PDBQT using OpenBabel")
        
        # Read molecule
        mol = Chem.SDMolSupplier(str(sdf_path), removeHs=False)[0]
        
        if mol is None:
            raise ValueError("Could not read molecule from SDF")
        
        # Add hydrogens if missing
        mol = Chem.AddHs(mol, addCoords=True)
        
        # Save as PDB first
        temp_pdb = pdbqt_path.with_suffix('.pdb')
        Chem.MolToPDBFile(mol, str(temp_pdb))
        
        # Convert PDB to PDBQT using OpenBabel
        cmd = [
            "obabel",
            str(temp_pdb),
            "-O", str(pdbqt_path),
            "-xh"  # Add hydrogens
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        
        # Clean up temp file
        temp_pdb.unlink()
        
        if not pdbqt_path.exists():
            raise RuntimeError("PDBQT file was not created")
        
        logger.info(f"Successfully converted to PDBQT: {pdbqt_path}")
        
    except subprocess.CalledProcessError as e:
        logger.error(f"OpenBabel conversion failed: {e.stderr}")
        raise RuntimeError(f"Format conversion failed: {e.stderr}")
    except Exception as e:
        logger.error(f"Conversion error: {str(e)}")
        raise RuntimeError(f"Failed to convert SDF to PDBQT: {str(e)}")


def validate_pdbqt(pdbqt_path: Path) -> bool:
    """
    Validate PDBQT file has required content
    
    Args:
        pdbqt_path: Path to PDBQT file
        
    Returns:
        True if valid, False otherwise
    """
    try:
        content = pdbqt_path.read_text()
        
        # Check for required PDBQT elements
        has_atoms = 'ATOM' in content or 'HETATM' in content
        has_root = 'ROOT' in content or 'TORSDOF' in content
        
        if not has_atoms:
            logger.warning(f"PDBQT file missing ATOM records: {pdbqt_path}")
            return False
        
        logger.info(f"PDBQT validation passed: {pdbqt_path}")
        return True
        
    except Exception as e:
        logger.error(f"PDBQT validation failed: {str(e)}")
        return False
