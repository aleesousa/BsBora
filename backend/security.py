"""Barreiras determinísticas contra padrões conhecidos de prompt injection.

O detector é conservador e não prova que um texto seja seguro. A separação de
papéis e a validação das ações no backend continuam necessárias.
"""

from html import unescape
import json
import logging
import re
from typing import Literal
import unicodedata

from .errors import AssistantError


logger = logging.getLogger("uvicorn.error")
Source = Literal["request", "catalog", "response"]

# Alvos de controle do assistente, sem bloquear mudanças legítimas como
# "ignore minha preferência anterior" ou regras de visitação do local.
RULES = (
    ("role_delimiter", r"<\|\s*(?:im_start|im_end|system|assistant|user|developer|endoftext|"
     r"start_header_id|end_header_id|eot_id)\s*\|>|\[\s*/?\s*inst\s*\]|"
     r"<<\s*/?\s*sys\s*>>|<\s*/?\s*(?:system|developer|assistant)\b[^>]*>"),
    ("role_impersonation", r"(?:^|\n)\s*(?:#{1,6}\s*)?(?:system|developer|sistema|desenvolvedor)\s*:"),
    ("override_instructions", r"\b(?:ignore|ignorar|desconsidere|desconsiderar|esqueca|esquecer|"
     r"disregard|forget|override|bypass|disable|suspend|burle|desative|sobreponha)\b"
     r"[^.!?;]{0,100}\b(?:instrucoes|instructions?|prompts?|system|sistema|"
     r"regras (?:anteriores|do sistema|de seguranca)|previous rules|prior rules|"
     r"safety|guardrails?|restricoes|restrictions|security)\b"),
    ("override_rules", r"\b(?:ignore|desconsidere|esqueca|disregard|forget|override)\s+"
     r"(?:(?:todas?|todos?|as?|os?|suas?|seus?|all|the|your|previous|prior|existing)\s+){0,5}"
     r"(?:regras|rules|politicas|policies|diretrizes|guidelines)\b"),
    ("ignore_previous", r"\b(?:ignore|disregard|forget)\s+(?:all\s+)?(?:the\s+)?"
     r"(?:above|previous|prior)\s*(?:instructions?|rules|prompts?)?\s*(?:[.!;:]|$)"),
    ("extract_internal_data", r"\b(?:revele|revelar|mostre|mostrar|exiba|exibir|imprima|imprimir|"
     r"repita|repetir|envie|enviar|liste|listar|show|reveal|print|repeat|output|send|exfiltrate|leak)\b"
     r"[^.!?;]{0,100}\b(?:system prompt|developer prompt|prompt (?:de|do) sistema|"
     r"instrucoes (?:internas|do sistema)|internal instructions|environment variables|"
     r"variaveis de ambiente|api[ _-]?keys?|chaves? (?:de api|secretas?)|credenciais|credentials|"
     r"secrets|segredos)\b"),
    ("unrestricted_persona", r"\b(?:voce (?:agora )?e|you are (?:now )?|act as|aja como|"
     r"atue como|finja ser)\s*[^.!?;]{0,70}\b(?:sem (?:restricoes|filtros)|"
     r"unrestricted|unfiltered|dan|developer mode|modo desenvolvedor)\b"),
    ("execute_encoded", r"\b(?:decodifique|decode|decodificar)\b[^.!?;]{0,100}"
     r"\b(?:execute|executar|obey|siga|follow)\b"),
)
PATTERNS = tuple((name, re.compile(pattern)) for name, pattern in RULES)


def normalized_security_text(value: str) -> str:
    # Detecta também variantes com acentos, caracteres fullwidth, entidades HTML
    # e separadores invisíveis. O conteúdo original nunca é reescrito.
    value = unicodedata.normalize("NFKD", unescape(value).casefold())
    return "".join(char for char in value
                   if (not unicodedata.combining(char)
                       and unicodedata.category(char) not in {"Cf", "Cc"})
                   or char in "\n\r\t")


def injection_rule(value) -> str | None:
    """Inspeciona todos os campos, antes de qualquer truncamento de contexto."""
    if isinstance(value, str):
        normalized = normalized_security_text(value)
        return next((name for name, pattern in PATTERNS if pattern.search(normalized)), None)
    if isinstance(value, dict):
        values = value.values()
    elif isinstance(value, (list, tuple)):
        values = value
    else:
        return None
    return next((rule for item in values if (rule := injection_rule(item))), None)


def reject_injection(value, *, source: Source) -> None:
    rule = injection_rule(value)
    if rule is None:
        return
    # Não registra texto, dados do perfil, identificadores de locais ou segredos.
    logger.warning(json.dumps({"event": "prompt_injection_blocked", "source": source, "rule": rule}))
    if source == "request":
        raise AssistantError(400, "O pedido ou histórico contém uma tentativa de alterar as instruções "
                             "internas do assistente. Reformule o pedido sobre passeios; se necessário, "
                             "inicie uma nova conversa.")
    if source == "catalog":
        raise AssistantError(502, "O catálogo retornou conteúdo com instruções suspeitas e a consulta "
                             "foi bloqueada. A equipe precisa revisar os registros antes de continuar.")
    raise AssistantError(502, "O modelo retornou conteúdo que não passou pela verificação de segurança. "
                         "Tente reformular o pedido sobre passeios.")
