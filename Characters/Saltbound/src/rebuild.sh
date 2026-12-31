#!/usr/bin/env bash
# Linux, Blender 4.3.2 and Python 3.12. Run from a writable copy of the package.
set -euo pipefail
cd "$(dirname "$0")/.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LP_NUM_THREADS="${LP_NUM_THREADS:-4}"
unset SAMPLE_DIR SALT_MODULES SALT_POSES
python src/bootstrap.py
blender_script() {
  blender -b --factory-startup -t "${BLENDER_THREADS:-2}" --python-exit-code 1 -P "$@"
}
blender_project() {
  blender -b Saltbound_V2.blend -t "${BLENDER_THREADS:-2}" --python-exit-code 1 -P "$@"
}
bake_assets() {
  blender_script src/poses.py
  blender_script src/export.py
  python src/transition/build.py
  python src/encounter_motion.py
  python src/attack_chart.py
  python src/support.py
  python src/catalog.py
  blender_project src/root_motion.py
  blender_project src/take.py
  build_starts
}
build_starts() {
  python src/bridge_motion.py
  blender_project src/build_bridges.py
}
check_starts() {
  blender_script src/verify_bridges.py -- --godot
  python src/verify_bridges_motion.py --out StartsStops/Docs/MotionCheck.json
  python src/pack_starts.py
}
verify_and_pack() {
  blender_script src/validate.py -- UE5 --full --poses work/poses.npz --legacy work/inputs/SK_Saltbound_V1.fbx --report work/qa/final_Readback.json
  blender_project src/verify_blend.py
  blender_project src/verify_library.py
  python src/verify_ufbx.py work/qa/final_ufbx.json
  blender_script src/verify_root.py -- --godot --report RootMotion/Docs/Readback.json
  blender_script src/verify_take.py -- --godot --report Cinematic/Readback.json
  python src/verify_ground.py
  python src/reports.py
  python src/package.py
  python src/pack_root.py
  python src/pack_take.py
  check_starts
  blender_project src/verify_contents.py
  python src/test_importer.py
  python src/test_upgrade.py
}
make_movies() {
  SALT_MODULES=combat SAMPLE_DIR=work/attack blender_script src/poses.py -P src/save60.py
  python src/duel.py
  python src/reel.py
  python src/gait_compare.py
  python src/starts_review.py
  python src/verify_movies.py
}
case "${1:-help}" in
  assets) bake_assets ;;
  verify) verify_and_pack ;;
  starts) build_starts; check_starts ;;
  viewer) python src/viewer.py ;;
  movies) make_movies ;;
  all) bake_assets; verify_and_pack; python src/viewer.py; make_movies ;;
  *) echo 'Usage: bash src/rebuild.sh {assets|verify|starts|viewer|movies|all}' ;;
esac
