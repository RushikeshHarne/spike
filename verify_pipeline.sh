#!/bin/bash
# Comprehensive Verification Script for DiffDock + Vina Pipeline

set -e

RESULTS_DIR="${1:-./results}"

echo "=========================================="
echo "Pipeline Verification Script"
echo "=========================================="
echo "Checking results in: $RESULTS_DIR"
echo ""

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

check_pass() {
    echo -e "${GREEN}✓${NC} $1"
}

check_fail() {
    echo -e "${RED}✗${NC} $1"
}

check_warn() {
    echo -e "${YELLOW}⚠${NC} $1"
}

# 1. Check Pipeline Execution
echo "1. Checking Pipeline Execution..."
if [ -f "pipeline.log" ]; then
    check_pass "pipeline.log exists"
    
    if grep -q "STEP 1: Running DiffDock" pipeline.log; then
        check_pass "DiffDock step initiated"
    else
        check_fail "DiffDock step not found in logs"
    fi
    
    if grep -q "BRIDGE: Calculating 3D centroid" pipeline.log; then
        check_pass "Bridge logic executed"
    else
        check_fail "Bridge logic not found in logs"
    fi
    
    if grep -q "STEP 2: Running AutoDock Vina" pipeline.log; then
        check_pass "Vina step initiated"
    else
        check_fail "Vina step not found in logs"
    fi
    
    if grep -q "PIPELINE COMPLETED SUCCESSFULLY" pipeline.log; then
        check_pass "Pipeline completed successfully"
    else
        check_warn "Pipeline may not have completed successfully"
    fi
else
    check_fail "pipeline.log not found"
fi

echo ""

# 2. Verify DiffDock Output
echo "2. Verifying DiffDock Output..."
if [ -d "$RESULTS_DIR/diffdock" ]; then
    check_pass "DiffDock output directory exists"
    
    if [ -f "$RESULTS_DIR/diffdock/input.csv" ]; then
        check_pass "DiffDock input.csv created"
    else
        check_fail "input.csv not found"
    fi
    
    SDF_COUNT=$(find "$RESULTS_DIR/diffdock" -name "*.sdf" | wc -l)
    if [ "$SDF_COUNT" -gt 0 ]; then
        check_pass "Found $SDF_COUNT SDF pose files"
    else
        check_fail "No SDF pose files found"
    fi
else
    check_fail "DiffDock output directory not found"
fi

echo ""

# 3. Verify Bridge Logic
echo "3. Verifying Bridge Logic..."
if [ -d "$RESULTS_DIR/vina" ]; then
    check_pass "Vina directory exists"
    
    CONFIG_COUNT=$(find "$RESULTS_DIR/vina" -name "*_config.txt" | wc -l)
    if [ "$CONFIG_COUNT" -gt 0 ]; then
        check_pass "Found $CONFIG_COUNT Vina config files"
        
        # Check first config file
        FIRST_CONFIG=$(find "$RESULTS_DIR/vina" -name "*_config.txt" | head -1)
        if [ -f "$FIRST_CONFIG" ]; then
            if grep -q "center_x" "$FIRST_CONFIG" && \
               grep -q "center_y" "$FIRST_CONFIG" && \
               grep -q "center_z" "$FIRST_CONFIG"; then
                check_pass "Config contains centroid coordinates"
            else
                check_fail "Config missing centroid coordinates"
            fi
            
            if grep -q "size_x = 20.0" "$FIRST_CONFIG" && \
               grep -q "size_y = 20.0" "$FIRST_CONFIG" && \
               grep -q "size_z = 20.0" "$FIRST_CONFIG"; then
                check_pass "Config has correct 20Å search box"
            else
                check_warn "Search box size may not be 20Å"
            fi
        fi
    else
        check_fail "No Vina config files found"
    fi
else
    check_fail "Vina directory not found"
fi

echo ""

# 4. Verify Vina Output
echo "4. Verifying Vina Output..."
if [ -f "$RESULTS_DIR/vina/protein.pdbqt" ]; then
    check_pass "Protein PDBQT file exists"
else
    check_fail "Protein PDBQT not found"
fi

LIGAND_PDBQT_COUNT=$(find "$RESULTS_DIR/vina" -name "*_ligand.pdbqt" | wc -l)
if [ "$LIGAND_PDBQT_COUNT" -gt 0 ]; then
    check_pass "Found $LIGAND_PDBQT_COUNT ligand PDBQT files"
else
    check_fail "No ligand PDBQT files found"
fi

VINA_OUT_COUNT=$(find "$RESULTS_DIR/vina" -name "*_vina_out.pdbqt" | wc -l)
if [ "$VINA_OUT_COUNT" -gt 0 ]; then
    check_pass "Found $VINA_OUT_COUNT Vina output files"
else
    check_fail "No Vina output files found"
fi

echo ""

# 5. Verify Final JSON
echo "5. Verifying Final JSON Output..."
if [ -f "$RESULTS_DIR/summary.json" ]; then
    check_pass "summary.json exists"
    
    # Check JSON is valid
    if python3 -m json.tool "$RESULTS_DIR/summary.json" > /dev/null 2>&1; then
        check_pass "JSON is valid"
        
        # Check required fields
        if grep -q '"pipeline"' "$RESULTS_DIR/summary.json"; then
            check_pass "Contains pipeline field"
        fi
        
        if grep -q '"results"' "$RESULTS_DIR/summary.json"; then
            check_pass "Contains results array"
        fi
        
        if grep -q '"best_pose"' "$RESULTS_DIR/summary.json"; then
            check_pass "Contains best_pose field"
        fi
        
        if grep -q '"vina_affinity_kcal_mol"' "$RESULTS_DIR/summary.json"; then
            check_pass "Contains Vina affinity scores"
        fi
        
        if grep -q '"centroid"' "$RESULTS_DIR/summary.json"; then
            check_pass "Contains centroid coordinates"
        fi
        
        # Display summary
        echo ""
        echo "--- JSON Summary ---"
        python3 -c "
import json
with open('$RESULTS_DIR/summary.json') as f:
    data = json.load(f)
    print(f\"Pipeline: {data.get('pipeline', 'N/A')}\")
    print(f\"Total poses: {data.get('total_poses', 0)}\")
    if 'best_pose' in data and data['best_pose']:
        bp = data['best_pose']
        print(f\"Best pose: #{bp.get('pose_index', '?')}\")
        print(f\"  Vina affinity: {bp.get('vina_affinity_kcal_mol', 'N/A')} kcal/mol\")
        print(f\"  DiffDock confidence: {bp.get('diffdock_confidence', 'N/A')}\")
"
        echo "--------------------"
        
    else
        check_fail "JSON is invalid"
    fi
else
    check_fail "summary.json not found"
fi

echo ""
echo "=========================================="
echo "Verification Complete!"
echo "=========================================="
echo ""
echo "To view full results:"
echo "  cat $RESULTS_DIR/summary.json | python3 -m json.tool"
echo ""
echo "To view logs:"
echo "  cat pipeline.log"
echo ""
