# DiffDock + AutoDock Vina Integration Pipeline

## Overview
Modular proof-of-concept integrating DiffDock (blind docking) with AutoDock Vina (local refinement) in a single Docker container.

## Architecture

```
Input (Protein + Ligand)
         ↓
    [DiffDock] → Top 5 blind docking poses
         ↓
    [Bridge Logic]
         ├─ Calculate 3D centroid
         ├─ Generate 20Å search box
         └─ Convert SDF → PDBQT
         ↓
    [AutoDock Vina] → Refined affinity scores
         ↓
    Output (JSON summary)
```

## Components

- **pipeline.py**: Main orchestrator
- **bridge.py**: Centroid calculation, format conversion, Vina config generation
- **utils.py**: Logging, validation, output parsing
- **Dockerfile**: Complete environment with DiffDock + Vina

## Quick Start

### 1. Build Docker Image
```bash
docker build -t docking-pipeline .
```

### 2. Run Pipeline
```bash
docker run -v $(pwd)/data:/data -v $(pwd)/results:/app/results \
  docking-pipeline \
  python3 pipeline.py \
    --protein /data/protein.pdb \
    --ligand /data/ligand.sdf \
    --output /app/results
```

Or with SMILES:
```bash
docker run -v $(pwd)/results:/app/results \
  docking-pipeline \
  python3 pipeline.py \
    --protein /data/protein.pdb \
    --ligand "CC(=O)Oc1ccccc1C(=O)O" \
    --output /app/results
```

### 3. Local Testing (without Docker)
```bash
# Install dependencies
pip install torch numpy scipy rdkit biopython e3nn spyrmsd
apt-get install openbabel autodock-vina

# Run test
chmod +x test_pipeline.sh
./test_pipeline.sh
```

## Output Format

**results/summary.json**:
```json
{
  "pipeline": "DiffDock + AutoDock Vina Hybrid",
  "protein": "protein.pdb",
  "ligand": "ligand.sdf",
  "total_poses": 5,
  "results": [
    {
      "pose_index": 1,
      "pose_file": "rank1_confidence-2.34.sdf",
      "centroid": {"x": 10.5, "y": 15.2, "z": 8.7},
      "search_box_size": 20.0,
      "diffdock_confidence": -2.34,
      "vina_affinity_kcal_mol": -8.5,
      "vina_output": "pose_0_vina_out.pdbqt"
    }
  ],
  "best_pose": {
    "pose_index": 1,
    "vina_affinity_kcal_mol": -8.5,
    "diffdock_confidence": -2.34
  }
}
```

## Verification Steps

### 1. Check Pipeline Execution
```bash
# View logs
cat pipeline.log

# Expected output sections:
# - "STEP 1: Running DiffDock"
# - "BRIDGE: Calculating 3D centroid"
# - "STEP 2: Running AutoDock Vina"
# - "PIPELINE COMPLETED SUCCESSFULLY"
```

### 2. Verify DiffDock Output
```bash
# Check generated poses
ls results/diffdock/

# Should contain:
# - input.csv
# - index0_complex1/rank*.sdf (5 files)
```

### 3. Verify Bridge Logic
```bash
# Check Vina configs
cat results/vina/pose_0_config.txt

# Should show:
# - center_x, center_y, center_z (from centroid)
# - size_x = size_y = size_z = 20.0
```

### 4. Verify Vina Output
```bash
# Check PDBQT files
ls results/vina/*.pdbqt

# Should contain:
# - protein.pdbqt
# - pose_*_ligand.pdbqt
# - pose_*_vina_out.pdbqt
```

### 5. Verify Final JSON
```bash
# Pretty print summary
python3 -m json.tool results/summary.json

# Validate structure
jq '.results[0] | keys' results/summary.json
# Should show: pose_index, centroid, vina_affinity_kcal_mol, etc.
```

## Error Handling

The pipeline includes comprehensive error handling:

- **Missing atoms**: Logged with fallback to available atoms
- **Failed conversions**: Detailed error messages with troubleshooting
- **Invalid inputs**: Pre-validation before execution
- **DiffDock failures**: Captured stderr with context
- **Vina failures**: Config validation and output parsing

## Key Features

✓ Modular design (easy to swap components)  
✓ Comprehensive logging (pipeline.log)  
✓ Error handling at each step  
✓ JSON output for downstream analysis  
✓ Docker containerization  
✓ Support for both SDF and SMILES input  

## Requirements

- Docker (recommended) OR
- Python 3.10+
- CUDA 11.8+ (for DiffDock GPU acceleration)
- AutoDock Vina
- OpenBabel
- RDKit, PyTorch, BioPython

## Troubleshooting

**DiffDock fails to generate poses:**
- Check protein PDB format (must have coordinates)
- Verify ligand SMILES or SDF is valid
- Increase `--inference_steps` or `--samples_per_complex`

**Format conversion errors:**
- Ensure OpenBabel is installed: `which obabel`
- Check SDF has 3D coordinates: `obabel input.sdf -O test.pdb`

**Vina returns 0.0 affinity:**
- Check search box overlaps with binding site
- Verify PDBQT files have ATOM records
- Increase exhaustiveness in config

## License

MIT - For research and educational purposes
