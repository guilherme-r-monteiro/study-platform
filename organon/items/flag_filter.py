def not_flagged(item_column: str) -> str:
    return f"NOT EXISTS (SELECT 1 FROM item_flag f WHERE f.item_id = {item_column} AND f.handled_at IS NULL)"
