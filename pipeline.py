#!/usr/bin/env python3
"""
Bioinformatics Pipeline: DiffDock + AutoDock Vina Integration
Modular orchestrator for hybrid docking workflow
"""

import os
import sys
import json
import logging
import argparse
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple

from bridge import calculate_centroid, generate_vina_config, convert_sdf_to_pdbqt
from utils import setup_logging, validate_inputs, parse_diffdock_output

# Setup logging
logger = setup_logging()


class DockingPipeline:
    """Orchestrates DiffDock and AutoDock Vina integration"""
    
    def __init__(self, protein_path: str, ligand_input: str, output_dir: str = "./results"):
        self.protein_path = Path(protein_path)
        self.ligand_input = ligand_input
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Subdirectories
        self.diffdock_dir = self.output_dir / "diffdock"
        self.vina_dir = self.output_dir / "vina"
        self.diffdock_dir.mkdir(exist_ok=True)
        self.vina_dir.mkdir(exist_ok=True)
        
        logger.info(f"Pipeline initialized: protein={protein_path}, ligand={ligand_input}")
    
    def run_diffdock(self, top_n: int = 5) -> List[Path]:
        """
        Step 1: Run DiffDock for blind docking
        Returns: List of paths to top N pose SDF files
        """
        logger.info("=" * 60)
        logger.info("STEP 1: Running DiffDock for blind docking")
        logger.info("=" * 60)
        
        try:
            # Prepare input CSV for DiffDock
            csv_path = self.diffdock_dir / "input.csv"
            
            # Check if ligand is SMILES or file
            if self.ligand_input.endswith(('.sdf', '.mol', '.mol2')):
                ligand_col = str(Path(self.ligand_input).absolute())
                csv_content = f"protein_path,ligand_description,complex_name\n{self.protein_path.absolute()},{ligand_col},complex1"
            else:
                # Assume SMILES
                csv_content = f"protein_path,ligand_description,complex_name\n{self.protein_path.absolute()},{self.ligand_input},complex1"
            
            csv_path.write_text(csv_content)
            logger.info(f"Created DiffDock input CSV: {csv_path}")
            
            # Run DiffDock
            cmd = [
                "python3", "/app/DiffDock/inference.py",
                "--protein_ligand_csv", str(csv_path),
                "--out_dir", str(self.diffdock_dir),
                "--inference_steps", "20",
                "--samples_per_complex", str(top_n),
                "--batch_size", "1"
            ]
            
            logger.info(f"Executing: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            logger.info("DiffDock completed successfully")
            
            # Parse output poses
            poses = parse_diffdock_output(self.diffdock_dir, top_n)
            logger.info(f"Generated {len(poses)} poses from DiffDock")
            
            return poses
            
        except subprocess.CalledProcessError as e:
            logger.error(f"DiffDock failed: {e.stderr}")
            raise
        except Exception as e:
            logger.error(f"Error in DiffDock step: {str(e)}")
            raise
    
    def process_pose_with_vina(self, pose_path: Path, pose_idx: int) -> Dict:
        """
        Bridge + Step 2: Process single DiffDock pose with Vina
        """
        logger.info(f"\n--- Processing Pose {pose_idx + 1} ---")
        
        try:
            # BRIDGE: Calculate centroid from DiffDock pose
            logger.info("BRIDGE: Calculating 3D centroid from DiffDock pose")
            centroid = calculate_centroid(pose_path)
            logger.info(f"Centroid coordinates: x={centroid[0]:.3f}, y={centroid[1]:.3f}, z={centroid[2]:.3f}")
            
            # BRIDGE: Generate Vina search box (20Å x 20Å x 20Å)
            box_size = 20.0
            logger.info(f"BRIDGE: Creating {box_size}Å search box around centroid")
            
            # Convert ligand SDF to PDBQT
            ligand_pdbqt = self.vina_dir / f"pose_{pose_idx}_ligand.pdbqt"
            logger.info("BRIDGE: Converting SDF to PDBQT format")
            convert_sdf_to_pdbqt(pose_path, ligand_pdbqt)
            
            # Convert protein PDB to PDBQT (if not already done)
            protein_pdbqt = self.vina_dir / "protein.pdbqt"
            if not protein_pdbqt.exists():
                logger.info("Converting protein PDB to PDBQT")
                cmd = ["obabel", str(self.protein_path), "-O", str(protein_pdbqt), "-xr"]
                subprocess.run(cmd, check=True, capture_output=True)
            
            # Generate Vina config
            config_path = self.vina_dir / f"pose_{pose_idx}_config.txt"
            output_pdbqt = self.vina_dir / f"pose_{pose_idx}_vina_out.pdbqt"
            
            generate_vina_config(
                config_path=config_path,
                receptor=protein_pdbqt,
                ligand=ligand_pdbqt,
                center=centroid,
                size=(box_size, box_size, box_size),
                output=output_pdbqt
            )
            
            # STEP 2: Run AutoDock Vina
            logger.info("STEP 2: Running AutoDock Vina local refinement")
            cmd = ["vina", "--config", str(config_path)]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            logger.info("Vina refinement completed")
            
            # Parse Vina output for binding affinity
            affinity = self._parse_vina_affinity(result.stdout)
            logger.info(f"Vina binding affinity: {affinity} kcal/mol")
            
            # Get DiffDock confidence (if available in filename)
            confidence = self._extract_diffdock_confidence(pose_path)
            
            return {
                "pose_index": pose_idx + 1,
                "pose_file": str(pose_path.name),
                "centroid": {"x": centroid[0], "y": centroid[1], "z": centroid[2]},
                "search_box_size": box_size,
                "diffdock_confidence": confidence,
                "vina_affinity_kcal_mol": affinity,
                "vina_output": str(output_pdbqt.name)
            }
            
        except Exception as e:
            logger.error(f"Error processing pose {pose_idx}: {str(e)}")
            return {
                "pose_index": pose_idx + 1,
                "pose_file": str(pose_path.name),
                "error": str(e)
            }
    
    def _parse_vina_affinity(self, vina_output: str) -> float:
        """Extract binding affinity from Vina output"""
        for line in vina_output.split('\n'):
            if 'REMARK VINA RESULT:' in line or line.strip().startswith('1'):
                parts = line.split()
                for i, part in enumerate(parts):
                    try:
                        affinity = float(part)
                        if -50 < affinity < 50:  # Reasonable range
                            return affinity
                    except ValueError:
                        continue
        logger.warning("Could not parse Vina affinity, returning 0.0")
        return 0.0
    
    def _extract_diffdock_confidence(self, pose_path: Path) -> float:
        """Extract confidence score from DiffDock filename if available"""
        try:
            # DiffDock typically names files like: rank1_confidence-2.34.sdf
            name = pose_path.stem
            if 'confidence' in name:
                conf_str = name.split('confidence')[-1].replace('_', '').replace('-', '')
                return float(conf_str)
        except:
            pass
        return None
    
    def run(self) -> Dict:
        """Execute full pipeline"""
        logger.info("\n" + "=" * 60)
        logger.info("BIOINFORMATICS DOCKING PIPELINE STARTED")
        logger.info("=" * 60)
        
        # Validate inputs
        validate_inputs(self.protein_path, self.ligand_input)
        
        # Step 1: DiffDock
        diffdock_poses = self.run_diffdock(top_n=5)
        
        if not diffdock_poses:
            raise RuntimeError("No poses generated by DiffDock")
        
        # Step 2: Process each pose with Vina
        logger.info("\n" + "=" * 60)
        logger.info("STEP 2: Processing poses with AutoDock Vina")
        logger.info("=" * 60)
        
        results = []
        for idx, pose_path in enumerate(diffdock_poses):
            result = self.process_pose_with_vina(pose_path, idx)
            results.append(result)
        
        # Generate summary
        summary = {
            "pipeline": "DiffDock + AutoDock Vina Hybrid",
            "protein": str(self.protein_path.name),
            "ligand": self.ligand_input,
            "total_poses": len(results),
            "results": results,
            "best_pose": self._find_best_pose(results)
        }
        
        # Save JSON output
        output_json = self.output_dir / "summary.json"
        with open(output_json, 'w') as f:
            json.dump(summary, f, indent=2)
        
        logger.info("\n" + "=" * 60)
        logger.info("PIPELINE COMPLETED SUCCESSFULLY")
        logger.info("=" * 60)
        logger.info(f"Results saved to: {output_json}")
        
        return summary
    
    def _find_best_pose(self, results: List[Dict]) -> Dict:
        """Find pose with best (most negative) Vina affinity"""
        valid_results = [r for r in results if 'vina_affinity_kcal_mol' in r]
        if not valid_results:
            return None
        
        best = min(valid_results, key=lambda x: x['vina_affinity_kcal_mol'])
        return {
            "pose_index": best['pose_index'],
            "vina_affinity_kcal_mol": best['vina_affinity_kcal_mol'],
            "diffdock_confidence": best.get('diffdock_confidence')
        }


def main():
    parser = argparse.ArgumentParser(
        description="Modular DiffDock + AutoDock Vina Pipeline"
    )
    parser.add_argument(
        "--protein",
        required=True,
        help="Path to protein PDB file"
    )
    parser.add_argument(
        "--ligand",
        required=True,
        help="Path to ligand SDF file or SMILES string"
    )
    parser.add_argument(
        "--output",
        default="./results",
        help="Output directory (default: ./results)"
    )
    
    args = parser.parse_args()
    
    try:
        pipeline = DockingPipeline(
            protein_path=args.protein,
            ligand_input=args.ligand,
            output_dir=args.output
        )
        
        summary = pipeline.run()
        
        # Print summary
        print("\n" + "=" * 60)
        print("FINAL SUMMARY")
        print("=" * 60)
        print(json.dumps(summary, indent=2))
        
    except Exception as e:
        logger.error(f"Pipeline failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
