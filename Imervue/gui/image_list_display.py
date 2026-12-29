"""Render formatted image metadata without starting eager reads."""

from __future__ import annotations
from pathlib import Path
from Imervue.image.file_times import local_datetime
from Imervue.multi_language.language_wrapper import language_wrapper

from Imervue.gui.image_list_values import _fmt_size, _format_rating, _rating_for


class ImageListDisplayMixin:
    """Render formatted image metadata without starting eager reads."""

    @staticmethod
    def _label_value(row) -> str:
        from Imervue.user_settings.color_labels import get_color_label

        return (get_color_label(row.path) or "").title()

    def _resolution_value(self, row) -> str:
        if row.width and row.height:
            return f"{row.width}\u00d7{row.height}"
        return ""

    def _size_value(self, row) -> str:
        if row.size_kb is None:
            return ""
        return _fmt_size(row.size_kb)

    def _mtime_value(self, row) -> str:
        if row.mtime is None:
            return ""
        modified = local_datetime(row.mtime)
        return modified.strftime("%Y-%m-%d %H:%M") if modified else "—"

    def _display_value(self, row, col: int) -> str:
        if col == self.COL_LABEL:
            return self._label_value(row)
        if col == self.COL_RATING:
            return _format_rating(_rating_for(row.path))
        if col == self.COL_NAME:
            return self._name_value(row)
        if col == self.COL_RES:
            return self._resolution_value(row)
        if col == self.COL_SIZE:
            return self._size_value(row)
        if col == self.COL_TYPE:
            return Path(row.path).suffix.lstrip(".").upper()
        if col == self.COL_MTIME:
            return self._mtime_value(row)
        return ""

    @staticmethod
    def _name_value(row) -> str:
        name = Path(row.path).name
        if row.missing:
            lang = language_wrapper.language_word_dict
            return f"{name}  [{lang.get('tile_missing', 'Missing')}]"
        return name
