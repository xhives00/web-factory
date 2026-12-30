from django import forms
from django.utils.translation import gettext_lazy as _


class PbTimeForm(forms.Form):
    """Element concentrations (not oxides). Decimal comma or point both work."""

    U = forms.FloatField(label="U", min_value=0, localize=True)
    Th = forms.FloatField(label="Th", min_value=0, localize=True)
    Pb = forms.FloatField(label="Pb", min_value=0, localize=True)
    unit = forms.ChoiceField(
        label=_("Jednotka"),
        choices=[("wt", _("hm. %")), ("ppm", "ppm")],
        required=False,
        initial="wt",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("U", "Th", "Pb"):
            self.fields[name].widget.attrs.update({"inputmode": "decimal", "autocomplete": "off"})
