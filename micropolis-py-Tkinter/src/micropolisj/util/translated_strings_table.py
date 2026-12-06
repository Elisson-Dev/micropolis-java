"""Tabela de edição de traduções (equivalente a ``TranslatedStringsTable``).

No Java a classe estende ``JTable``; aqui ela é um ``tk.Frame`` que contém
um ``ttk.Treeview`` e um editor de célula em linha (``ttk.Entry``).
Toda a lógica de dados permanece no :class:`StringsModel`.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from micropolisj.util.strings_model import StringsModel


class TranslatedStringsTable(ttk.Frame):
    """Visão tabular vinculada a um :class:`StringsModel`."""

    def __init__(self, tm: StringsModel, master: tk.Misc | None = None) -> None:
        super().__init__(master)
        self.model = tm
        self._editor: ttk.Entry | None = None
        self._editor_row: int | None = None
        self._editor_col: int | None = None
        self._columns: list[str] = []

        self.tree = ttk.Treeview(self, show="headings", selectmode="browse")
        yscroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<Configure>", lambda _evt: self._cancel_edit())

        # Equivalente ao listener de estrutura do AbstractTableModel.
        self.model.addTableModelListener(self._on_model_changed)

        self.reload()

    # -- montagem da visão -------------------------------------------------

    def _on_model_changed(self) -> None:
        if len(self._columns) != self.model.getColumnCount():
            self.reload()

    def reload(self) -> None:
        """Reconstrói colunas e linhas a partir do modelo."""
        self._cancel_edit()

        col_count = self.model.getColumnCount()
        self._columns = [f"c{i}" for i in range(col_count)]
        self.tree.configure(columns=self._columns)

        for i in range(col_count):
            self.tree.heading(f"c{i}", text=self.model.getColumnName(i))
            width = 360 if i > 0 else 220
            self.tree.column(f"c{i}", width=width, minwidth=60, stretch=False)

        self.tree.delete(*self.tree.get_children())
        for row in range(self.model.getRowCount()):
            values = [
                "" if self.model.getValueAt(row, col) is None
                else self.model.getValueAt(row, col)
                for col in range(col_count)
            ]
            self.tree.insert("", "end", iid=str(row), values=values)

    #: Alias usado pela ferramenta ao atualizar a visão.
    refresh = reload

    # -- edição em linha ---------------------------------------------------

    def _on_double_click(self, event: tk.Event) -> None:
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        row_id = self.tree.identify_row(event.y)
        col_id = self.tree.identify_column(event.x)
        if not row_id or not col_id:
            return

        row = int(row_id)
        col = int(col_id.lstrip("#")) - 1
        if not self.model.isCellEditable(row, col):
            return

        bbox = self.tree.bbox(row_id, col_id)
        if not bbox:
            return
        x, y, width, height = bbox

        self._cancel_edit()
        value = self.model.getValueAt(row, col)
        self._editor = ttk.Entry(self.tree)
        self._editor.insert(0, "" if value is None else value)
        self._editor.select_range(0, "end")
        self._editor.place(x=x, y=y, width=width, height=height)
        self._editor.focus_set()

        self._editor_row = row
        self._editor_col = col
        self._editor.bind("<Return>", self._commit_edit)
        self._editor.bind("<KP_Enter>", self._commit_edit)
        self._editor.bind("<Escape>", self._cancel_edit)
        self._editor.bind("<FocusOut>", self._commit_edit)

    def _commit_edit(self, _event: tk.Event | None = None) -> None:
        if self._editor is None or self._editor_row is None or self._editor_col is None:
            return
        row = self._editor_row
        col = self._editor_col
        value = self._editor.get()

        editor = self._editor
        self._editor = None
        self._editor_row = None
        self._editor_col = None
        editor.destroy()

        self.model.setValueAt(value, row, col)
        item = self.tree.item(str(row))
        values = list(item.get("values", []))
        while len(values) < self.model.getColumnCount():
            values.append("")
        values[col] = value
        self.tree.item(str(row), values=values)

    def _cancel_edit(self, _event: tk.Event | None = None) -> None:
        editor = self._editor
        self._editor = None
        self._editor_row = None
        self._editor_col = None
        if editor is not None:
            editor.destroy()
