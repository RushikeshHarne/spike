#!/bin/bash
# Test script for DiffDock + Vina Pipeline

set -e

echo "=========================================="
echo "Pipeline Test Script"
echo "=========================================="

# Download test protein (if not exists)
if [ ! -f "test_protein.pdb" ]; then
    echo "Downloading test protein (1A2G)..."
    wget -q "https://files.rcsb.org/download/1A2G.pdb" -O test_protein.pdb
    echo "✓ Protein downloaded"
fi

# Test ligand SMILES (Aspirin)
TEST_SMILES="CC(=O)Oc1ccccc1C(=O)O"

echo ""
echo "Running pipeline with:"
echo "  Protein: test_protein.pdb"
echo "  Ligand: $TEST_SMILES (Aspirin)"
echo ""

# Run pipeline
python3 pipeline.py \
    --protein test_protein.pdb \
    --ligand "$TEST_SMILES" \
    --output ./test_results

echo ""
echo "=========================================="
echo "Test completed!"
echo "Check results in: ./test_results/summary.json"
echo "=========================================="
