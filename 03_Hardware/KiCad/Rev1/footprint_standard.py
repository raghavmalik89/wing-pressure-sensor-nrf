"""Native footprint fields for new component placement."""
import pcbnew as p


def apply_native_fields(footprint, reference_at=None, reference_angle=0):
    flipped = footprint.IsFlipped()
    silk = p.B_SilkS if flipped else p.F_SilkS
    reference = footprint.Reference()
    reference.SetLayer(silk)
    reference.SetMirrored(flipped)
    reference.SetKeepUpright(True)
    reference.SetTextSize(p.VECTOR2I(p.FromMM(.8), p.FromMM(.8)))
    reference.SetTextThickness(p.FromMM(.15))
    reference.SetTextAngleDegrees(reference_angle)
    reference.SetVisible(True)
    if reference_at is not None:
        reference.SetPosition(reference_at)
    footprint.Value().SetLayer(p.B_Fab if flipped else p.F_Fab)
    footprint.Value().SetVisible(False)
    return reference


def add_native_pin_label(footprint, value, position):
    flipped = footprint.IsFlipped()
    label = p.PCB_TEXT(footprint)
    label.SetText(value)
    label.SetLayer(p.B_SilkS if flipped else p.F_SilkS)
    label.SetMirrored(flipped)
    label.SetKeepUpright(True)
    label.SetTextSize(p.VECTOR2I(p.FromMM(1), p.FromMM(1)))
    label.SetTextThickness(p.FromMM(.15))
    label.SetPosition(position)
    footprint.Add(label)
