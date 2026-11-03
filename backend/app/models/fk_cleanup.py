"""User-approved removal of three covered single-column FKs only."""

REMOVED = {
    "FK_BuaTrongDot_maBuaAn": "BuaTrongDot",
    "FK_BuaTrongDot_maDotMua": "BuaTrongDot",
    "FK_DeXuatMon_maPhienBanSauDuyet": "DeXuatMon",
}


def apply_fk_cleanup(metadata):
    for name, table_name in REMOVED.items():
        table = metadata.tables["dbo." + table_name]
        constraint = next(c for c in table.foreign_key_constraints if c.name == name)
        table.constraints.remove(constraint)
        for element in constraint.elements:
            table.foreign_keys.remove(element)
            element.parent.foreign_keys.remove(element)
    return metadata
