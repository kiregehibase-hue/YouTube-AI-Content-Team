
from pathlib import Path

pipeline_file = Path("src/pipeline.py")
source = pipeline_file.read_text(encoding="utf-8")

# Prevent accidental duplicate application.
if "REMOTION_PREFLIGHT_EDIT" in source:
    raise SystemExit("Patch already appears to be applied. No changes made.")

# 1. Check Remotion before any expensive long-form video processing.
edit_anchor = """        if not original_video:
            return {'error': 'No source video. Run analyze step first.'}

        editor = VideoEditor(output_dir=self.exports_dir)
"""

edit_replacement = """        if not original_video:
            return {'error': 'No source video. Run analyze step first.'}

        # REMOTION_PREFLIGHT_EDIT: validate before cutting video or extracting audio.
        bridge = RemotionBridge()
        valid, message = bridge.validate_project()
        if not valid:
            return {
                'status': 'unavailable',
                'error': f'Remotion unavailable: {message}',
            }
        if not bridge.check_npm_installed():
            return {
                'status': 'dependencies_missing',
                'error': 'Remotion project exists, but node_modules is missing. '
                         'Dependency installation requires explicit approval.',
            }

        editor = VideoEditor(output_dir=self.exports_dir)
"""

if source.count(edit_anchor) != 1:
    raise SystemExit("Could not uniquely locate the long-form preflight insertion point.")

source = source.replace(edit_anchor, edit_replacement, 1)

# 2. Remove the old late check and automatic npm installation.
old_install_block = """        bridge = RemotionBridge()
        if not bridge.check_npm_installed():
            bridge.install_dependencies()

"""

if source.count(old_install_block) != 1:
    raise SystemExit("Could not uniquely locate the old automatic-install block.")

source = source.replace(old_install_block, "", 1)

# 3. Check Remotion before preparing Shorts.
shorts_anchor = """        if not highlights:
            return {'error': 'No highlights. Run analyze step first.'}

        # Select top 3-5 non-overlapping highlights (min 30s apart)
"""

shorts_replacement = """        if not highlights:
            return {'error': 'No highlights. Run analyze step first.'}

        # REMOTION_PREFLIGHT_SHORTS: stop before preparing Shorts if unavailable.
        bridge = RemotionBridge()
        valid, message = bridge.validate_project()
        if not valid:
            return {
                'status': 'unavailable',
                'error': f'Remotion unavailable: {message}',
            }
        if not bridge.check_npm_installed():
            return {
                'status': 'dependencies_missing',
                'error': 'Remotion project exists, but node_modules is missing. '
                         'Dependency installation requires explicit approval.',
            }

        # Select top 3-5 non-overlapping highlights (min 30s apart)
"""

if source.count(shorts_anchor) != 1:
    raise SystemExit("Could not uniquely locate the Shorts preflight insertion point.")

source = source.replace(shorts_anchor, shorts_replacement, 1)

# 4. Reuse the already validated bridge.
old_shorts_bridge = """        bridge = RemotionBridge()
        output_paths = bridge.render_all_shorts(shorts_props)
"""

new_shorts_bridge = """        output_paths = bridge.render_all_shorts(shorts_props)
"""

if source.count(old_shorts_bridge) != 1:
    raise SystemExit("Could not uniquely locate the Shorts bridge creation block.")

source = source.replace(old_shorts_bridge, new_shorts_bridge, 1)

# 5. Report individual rendering failures.
shorts_result_anchor = """            'shorts_count': len(output_paths),
            'shorts_manifest': [
"""

shorts_result_replacement = """            'shorts_count': len(output_paths),
            'short_failures': getattr(bridge, 'short_failures', []),
            'shorts_manifest': [
"""

if source.count(shorts_result_anchor) != 1:
    raise SystemExit("Could not uniquely locate the Shorts result block.")

source = source.replace(shorts_result_anchor, shorts_result_replacement, 1)

# Save only after all expected source sections have been found.
pipeline_file.write_text(source, encoding="utf-8")

print("Remotion preflight patch applied successfully.")
print("Long-form: checks Remotion before FFmpeg work.")
print("Shorts: checks Remotion before preparing clips.")
print("Automatic npm installation: removed.")
print("Short rendering failures: included in pipeline results.")
