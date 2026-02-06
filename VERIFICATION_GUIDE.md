# Quick Reference: Final Commands & Verification

## 🚀 Final Commands to Run the Pipeline

### Option 1: Using Docker (Recommended)

```bash
# 1. Build the Docker image
docker build -t docking-pipeline .

# 2. Run with your data
docker run -v $(pwd)/data:/data -v $(pwd)/results:/app/results \
  docking-pipeline \
  python3 pipeline.py \
    --protein /data/your_protein.pdb \
    --ligand /data/your_ligand.sdf \
    --output /app/results

# Or with SMILES
docker run -v $(pwd)/results:/app/results \
  docking-pipeline \
  python3 pipeline.py \
    --protein /data/protein.pdb \
    --ligand "CC(=O)Oc1ccccc1C(=O)O" \
    --output /app/results
```

### Option 2: Local Testing (Without Docker)

```bash
# 1. Install dependencies
pip install torch numpy scipy rdkit biopython e3nn spyrmsd
sudo apt-get install openbabel autodock-vina

# 2. Run test with sample data
./test_pipeline.sh

# 3. Or run with your own data
python3 pipeline.py \
  --protein your_protein.pdb \
  --ligand your_ligand.sdf \
  --output ./results
```

---

## ✅ How to Verify Everything Works

### Automated Verification

```bash
# Run comprehensive verification script
./verify_pipeline.sh ./results
```

This checks:
- ✓ Pipeline execution logs
- ✓ DiffDock pose generation
- ✓ Bridge logic (centroid calculation, 20Å box)
- ✓ Format conversions (SDF → PDBQT)
- ✓ Vina refinement outputs
- ✓ Final JSON structure

### Manual Verification Steps

#### 1. Check Pipeline Completed Successfully
```bash
cat pipeline.log | grep "PIPELINE COMPLETED SUCCESSFULLY"
```
**Expected**: Should show success message

#### 2. Verify DiffDock Generated 5 Poses
```bash
ls -la results/diffdock/index0_*/rank*.sdf
```
**Expected**: 5 SDF files (rank1.sdf through rank5.sdf)

#### 3. Verify Bridge Logic Calculated Centroids
```bash
cat pipeline.log | grep "Centroid coordinates"
```
**Expected**: Lines showing x, y, z coordinates for each pose

#### 4. Verify 20Å Search Box Configuration
```bash
cat results/vina/pose_0_config.txt
```
**Expected Output**:
```
receptor = results/vina/protein.pdbqt
ligand = results/vina/pose_0_ligand.pdbqt

center_x = 10.500
center_y = 15.200
center_z = 8.700

size_x = 20.0
size_y = 20.0
size_z = 20.0

out = results/vina/pose_0_vina_out.pdbqt
exhaustiveness = 8
num_modes = 1
```

#### 5. Verify Format Conversions (SDF → PDBQT)
```bash
ls results/vina/*.pdbqt
```
**Expected Files**:
- `protein.pdbqt` (converted receptor)
- `pose_0_ligand.pdbqt` through `pose_4_ligand.pdbqt` (converted ligands)
- `pose_0_vina_out.pdbqt` through `pose_4_vina_out.pdbqt` (Vina outputs)

#### 6. Verify Vina Binding Affinities
```bash
cat pipeline.log | grep "Vina binding affinity"
```
**Expected**: Lines showing affinity scores in kcal/mol (e.g., -8.5 kcal/mol)

#### 7. Verify Final JSON Output
```bash
python3 -m json.tool results/summary.json
```
**Expected Structure**:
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
      "centroid": {
        "x": 10.5,
        "y": 15.2,
        "z": 8.7
      },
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

#### 8. Validate JSON Fields
```bash
jq '.results[0] | keys' results/summary.json
```
**Expected Keys**:
```json
[
  "centroid",
  "diffdock_confidence",
  "pose_file",
  "pose_index",
  "search_box_size",
  "vina_affinity_kcal_mol",
  "vina_output"
]
```

---

## 📊 Understanding the Results

### Key Metrics

1. **DiffDock Confidence Score**: Lower (more negative) = better predicted binding
2. **Vina Affinity (kcal/mol)**: More negative = stronger binding
3. **Centroid**: 3D geometric center of the ligand pose
4. **Search Box**: 20Å × 20Å × 20Å cube around centroid for local refinement

### Best Pose Selection

The pipeline automatically identifies the best pose based on the **most negative Vina affinity score**.

```bash
# View best pose
jq '.best_pose' results/summary.json
```

---

## 🔍 Troubleshooting

### If DiffDock Fails
```bash
# Check DiffDock logs
cat pipeline.log | grep -A 10 "STEP 1: Running DiffDock"

# Common issues:
# - Invalid protein PDB format
# - Invalid SMILES string
# - Missing DiffDock model weights
```

### If Format Conversion Fails
```bash
# Check OpenBabel is installed
which obabel

# Test manual conversion
obabel results/diffdock/index0_complex1/rank1.sdf -O test.pdbqt -xh
```

### If Vina Returns 0.0 Affinity
```bash
# Check PDBQT has atoms
grep "ATOM" results/vina/pose_0_ligand.pdbqt

# Check search box overlaps binding site
cat results/vina/pose_0_config.txt
```

---

## 📁 Expected Directory Structure

```
results/
├── summary.json                    # Final JSON output
├── diffdock/
│   ├── input.csv
│   └── index0_complex1/
│       ├── rank1_confidence-2.34.sdf
│       ├── rank2_confidence-1.89.sdf
│       ├── rank3_confidence-1.56.sdf
│       ├── rank4_confidence-1.23.sdf
│       └── rank5_confidence-0.98.sdf
└── vina/
    ├── protein.pdbqt
    ├── pose_0_ligand.pdbqt
    ├── pose_0_config.txt
    ├── pose_0_vina_out.pdbqt
    ├── pose_1_ligand.pdbqt
    ├── pose_1_config.txt
    ├── pose_1_vina_out.pdbqt
    └── ... (poses 2-4)
```

---

## 🎯 Success Criteria Checklist

- [ ] Pipeline completes without errors
- [ ] 5 DiffDock poses generated
- [ ] Centroid calculated for each pose
- [ ] 20Å search box configured for each pose
- [ ] SDF files converted to PDBQT format
- [ ] Vina refinement runs for all poses
- [ ] Binding affinities calculated (non-zero values)
- [ ] summary.json contains all required fields
- [ ] Best pose identified and reported

---

## 📞 Quick Commands Summary

```bash
# Build and run
docker build -t docking-pipeline .
docker run -v $(pwd)/results:/app/results docking-pipeline python3 pipeline.py --protein /data/protein.pdb --ligand "SMILES_STRING" --output /app/results

# Verify
./verify_pipeline.sh ./results

# View results
cat results/summary.json | python3 -m json.tool

# Check logs
cat pipeline.log | grep -E "(STEP|BRIDGE|COMPLETED)"
```
