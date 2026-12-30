"""Total-lead (chemical) age in the U-Th-Pb system, plus accumulated alpha dose.

Model (same as the original C program cited in V. Strunga's thesis):

    Pb = N238 (e^(l238 t) - 1) + N235 (e^(l235 t) - 1) + N232 (e^(l232 t) - 1)
    Da = 8 N238 (e^(l238 t) - 1) + 7 N235 (e^(l235 t) - 1) + 6 N232 (e^(l232 t) - 1)

N are present-day numbers of atoms per gram, t is the age in years.
Decay constants: Steiger & Jäger (1977), doi:10.1016/0012-821X(77)90060-7.

The original program stepped through time in decades of 1e10 ... 1e4 years and
returned the first step past the bracket, so it was only good to ~1e4-1e5
years, returned 10 000 years for anything younger than 100 ka, went negative
for Pb = 0 and never finished for U = Th = 0. Here the same equation is solved
by bisection to full floating-point precision.
"""
import math

from django.shortcuts import render
from django.utils.translation import gettext as _

from ..forms import PbTimeForm

AVOGADRO = 6.022e23
M_U, M_TH, M_PB = 238.029, 232.037, 207.2          # g/mol, as in the original program
F_238, F_235 = 0.9928, 0.0072                       # atomic fractions of natural U
L_238, L_235, L_232 = 1.55125e-10, 9.8485e-10, 4.9475e-11   # 1/yr
ALPHAS_238, ALPHAS_235, ALPHAS_232 = 8, 7, 6        # alpha decays per decay chain

UNIT_DIVISOR = {"wt": 100.0, "ppm": 1.0e6}          # concentration -> mass fraction
EARTH_AGE = 4.567e9
MAX_AGE = 1.0e11                                    # beyond this the inputs make no sense
N_SAMPLES = 240

# International Chronostratigraphic Chart v2024/12 — base of each unit, Ma.
def _periods():
    return [
        (2.58, _("kvartér")), (23.04, _("neogén")), (66.0, _("paleogén")),
        (143.1, _("křída")), (201.4, _("jura")), (251.902, _("trias")),
        (298.9, _("perm")), (358.86, _("karbon")), (419.62, _("devon")),
        (443.1, _("silur")), (486.85, _("ordovik")), (538.8, _("kambrium")),
        (1000.0, _("neoproterozoikum")), (1600.0, _("mezoproterozoikum")),
        (2500.0, _("paleoproterozoikum")), (4031.0, _("archaikum")),
        (4567.0, _("hadaikum")),
    ]


def _eras():
    return [
        (66.0, _("kenozoikum")), (251.902, _("mezozoikum")), (538.8, _("paleozoikum")),
        (2500.0, _("proterozoikum")), (4031.0, _("archaikum")), (4567.0, _("hadaikum")),
    ]


def atoms_per_gram(U, Th, Pb, unit="wt"):
    """Present-day atoms per gram: (238U, 235U, 232Th, Pb)."""
    d = UNIT_DIVISOR[unit]
    n_u = U / d * AVOGADRO / M_U
    return (F_238 * n_u, F_235 * n_u, Th / d * AVOGADRO / M_TH, Pb / d * AVOGADRO / M_PB)


def radiogenic_parts(n238, n235, n232, t):
    """Atoms of Pb produced over t years by each parent (present-day N)."""
    return (n238 * math.expm1(L_238 * t), n235 * math.expm1(L_235 * t), n232 * math.expm1(L_232 * t))


def alpha_dose(n238, n235, n232, t):
    """Alpha decays per gram accumulated over t years (eq. 7 incl. the Th term)."""
    p238, p235, p232 = radiogenic_parts(n238, n235, n232, t)
    return ALPHAS_238 * p238 + ALPHAS_235 * p235 + ALPHAS_232 * p232


def solve_age(n238, n235, n232, n_pb):
    """Age in years for which the parents would have produced n_pb atoms of Pb."""
    if n_pb < 0 or min(n238, n235, n232) < 0:
        raise ValueError(_("Koncentrace nemohou být záporné."))
    if n238 + n235 + n232 <= 0:
        raise ValueError(_("Zadejte nenulový obsah U nebo Th — bez mateřských prvků nelze stáří určit."))
    if n_pb == 0:
        return 0.0

    def produced(t):
        return sum(radiogenic_parts(n238, n235, n232, t))

    if produced(MAX_AGE) < n_pb:
        raise ValueError(_("Obsah Pb je vůči U a Th příliš vysoký — vyšlo by stáří přes 100 miliard let. Zkontrolujte vstupy a jednotky."))

    lo, hi = 0.0, MAX_AGE
    for _i in range(200):                    # monotonic function -> bisection always converges
        mid = 0.5 * (lo + hi)
        if mid == lo or mid == hi:
            break
        if produced(mid) < n_pb:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# Kept for backwards compatibility with the old function name / signature.
def pb_time(U, Th, Pb):
    return solve_age(*atoms_per_gram(U, Th, Pb))


def _round_sig(x, sig=4):
    if x == 0:
        return 0.0, 0
    decimals = max(0, sig - 1 - int(math.floor(math.log10(abs(x)))))
    return round(x, decimals), decimals


def describe_age(t_years):
    """Age in the unit a geologist would read, plus a plain-language duration."""
    if t_years >= 1e6:
        value, decimals = _round_sig(t_years / 1e6)
        unit = "Ma"
    elif t_years >= 1e3:
        value, decimals = _round_sig(t_years / 1e3)
        unit = "ka"
    else:
        value, decimals = round(t_years), 0
        unit = _("let")

    if t_years >= 1e9:
        plain_value, plain_decimals = _round_sig(t_years / 1e9, 3)
        plain_unit = _("mld. let")
    elif t_years >= 1e6:
        plain_value, plain_decimals = _round_sig(t_years / 1e6, 3)
        plain_unit = _("mil. let")
    elif t_years >= 1e3:
        plain_value, plain_decimals = _round_sig(t_years / 1e3, 3)
        plain_unit = _("tis. let")
    else:
        plain_value, plain_decimals, plain_unit = round(t_years), 0, _("let")

    ma = t_years / 1e6
    period = next((name for base, name in _periods() if ma <= base), None)
    era = next((name for base, name in _eras() if ma <= base), None)
    return {
        "value": value, "decimals": decimals, "unit": unit,
        "plain_value": plain_value, "plain_decimals": plain_decimals, "plain_unit": plain_unit,
        "period": period, "era": era if era != period else None,
        "older_than_earth": t_years > EARTH_AGE,
    }


def timeline(U, Th, unit, n238, n235, n232, t_years, n=N_SAMPLES):
    """The system from crystallisation (elapsed = 0) to today (elapsed = t).

    At each moment: how much U and Th was still there, how much radiogenic Pb
    had accumulated and what alpha dose the mineral had received so far.
    Concentrations are in the same unit as the inputs, relative to today's mass.
    """
    d = UNIT_DIVISOR[unit]
    full = radiogenic_parts(n238, n235, n232, t_years)
    rows = []
    for i in range(n + 1):
        elapsed = t_years * i / n
        left = t_years - elapsed                     # years still to go until today
        later = radiogenic_parts(n238, n235, n232, left)
        done = [a - b for a, b in zip(full, later)]  # produced between formation and this moment
        rows.append({
            "elapsed": elapsed,
            "ago": left,
            "U": U * (F_238 * math.exp(L_238 * left) + F_235 * math.exp(L_235 * left)),
            "Th": Th * math.exp(L_232 * left),
            "Pb": sum(done) / AVOGADRO * M_PB * d,
            "dose": ALPHAS_238 * done[0] + ALPHAS_235 * done[1] + ALPHAS_232 * done[2],
        })
    return rows


def calculate(U, Th, Pb, unit="wt"):
    n238, n235, n232, n_pb = atoms_per_gram(U, Th, Pb, unit)
    t_years = solve_age(n238, n235, n232, n_pb)
    parts = radiogenic_parts(n238, n235, n232, t_years)
    total = sum(parts) or 1.0
    return {
        "t_years": t_years,
        "age": describe_age(t_years),
        "dose": alpha_dose(n238, n235, n232, t_years),
        "shares": [100.0 * p / total for p in parts] if t_years > 0 else None,
        "samples": timeline(U, Th, unit, n238, n235, n232, t_years) if t_years > 0 else None,
        "inputs": {"U": U, "Th": Th, "Pb": Pb, "unit": unit},
    }


def view_pb_time(request, program):
    submitted = any(k in request.GET for k in ("U", "Th", "Pb"))
    data = request.GET if submitted else (request.POST or None)
    form = PbTimeForm(data)
    result = None
    err = None

    if data is not None and form.is_valid():
        try:
            cd = form.cleaned_data
            result = calculate(cd["U"], cd["Th"], cd["Pb"], cd["unit"] or "wt")
        except (ValueError, OverflowError) as e:
            err = str(e)

    constants = {"l238": L_238, "l235": L_235, "l232": L_232}
    return render(
        request,
        "programy/pb_time.html",
        {
            "form": form,
            "result": result,
            "err": err,
            "program": program,
            "constants": constants,
            "earth_age_ma": EARTH_AGE / 1e6,
            "eras": [{"base": b, "name": nm} for b, nm in _eras()],
            # old context names, still used by the plain shared template
            "out": f"{result['t_years']:.6e}" if result else None,
            "out_ma": result["t_years"] / 1e6 if result else None,
        },
    )
