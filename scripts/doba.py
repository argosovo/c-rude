# -*- coding: utf-8 -*-
"""Denní doba: období podle místního času a poznání deploye (pro páteční komentář)."""
import os
import sys
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pribeh import _bez_cd, _bez_prefixu, _segmenty, _tokeny  # noqa: E402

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


# Programy, u kterých slovo „deploy“ v argumentech není deploy (výpis, hledání…)
NE_DEPLOY = {"echo", "printf", "cat", "less", "more", "head", "tail", "grep", "rg", "ls", "vim", "nano", "code"}


def je_deploy(prikaz: str) -> bool:
    """Deploy kdekoliv v příkazu (`git commit … && git push`): první dvě slova segmentu
    v DEPLOY_KLICE, „deploy“ v názvu programu (`./deploy.sh`), nebo slovo `deploy`
    mezi prvními argumenty (`npm run deploy`, `vercel deploy`, `npx wrangler deploy`)."""
    tokeny, _ = _tokeny(prikaz)
    for segment in _segmenty(_bez_cd(tokeny)):
        segment = _bez_prefixu(segment)
        if not segment:
            continue
        program = os.path.basename(segment[0])
        if " ".join([program] + segment[1:2]) in DEPLOY_KLICE or "deploy" in program:
            return True
        if program not in NE_DEPLOY and "deploy" in segment[1:3]:
            return True
    return False
