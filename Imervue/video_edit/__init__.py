"""The Video Edit tab: cut a video into segments, change it, and export it with ffmpeg.

``project`` and ``ffmpeg_command`` are pure (no Qt) and hold the segment list,
the export settings and the ffmpeg command line built from them. ``workers``
runs ffmpeg off the GUI thread; ``timeline_widget``, ``settings_panel`` and
``workspace`` are the Qt shell, built the first time the tab is opened.
"""
