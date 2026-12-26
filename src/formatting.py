def rupiah(value) -> str:
    """Format an amount with Indonesian thousands separators: 52500 -> Rp52.500."""
    return f"Rp{round(float(value)):,}".replace(",", ".")
