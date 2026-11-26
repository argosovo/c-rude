# -*- coding: utf-8 -*-
"""Denní doba: období podle místního času a poznání deploye (pro páteční komentář)."""
import os
import sys
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pribeh import _bez_cd, _bez_prefixu, _segmenty, _tokeny, klic_prikazu  # noqa: E402

DEPLOY_KLICE = {
    "git push", "npm publish", "docker push", "kubectl apply", "helm upgrade", "helm install",
    "terraform apply", "fly deploy", "flyctl deploy",
}


def obdobi(ted: datetime) -> Optional[str]:
    """noc 23–5, pondělí ráno 5–11, pátek odpoledne 13–23, víkend 5–23, jinak None."""
    hodina, den = ted.hour, ted.weekday()  # 0 = pondělí
    if hodina >= 23 or hodina < 5:
        return "noc"
    if den == 0 and hodina < 11:
        return "pondelni-rano"
    if den == 4 and hodina >= 13:
        return "patecni-odpoledne"
    if den >= 5:
        return "vikend"
    return None


def je_deploy(prikaz: str) -> bool:
    """Deploy: první dvě slova (`kubectl apply`) nebo klíč příkazu v DEPLOY_KLICE,
    nebo slovo „deploy“ v klíči (`npm run deploy`) či v názvu programu (`./deploy.sh`)."""
    klic = klic_prikazu(prikaz)
    tokeny, _ = _tokeny(prikaz)
    segmenty = _segmenty(_bez_cd(tokeny))
    segment = _bez_prefixu(segmenty[0]) if segmenty else []
    if not segment:
        return False
    prvni_dve = " ".join([os.path.basename(segment[0])] + segment[1:2])
    return (
        prvni_dve in DEPLOY_KLICE or klic in DEPLOY_KLICE or "deploy" in klic
        or "deploy" in os.path.basename(segment[0])
    )
