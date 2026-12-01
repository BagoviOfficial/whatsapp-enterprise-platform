from .ai_openai_compatible import OpenAICompatibleAdapter
from .meta_whatsapp import MetaWhatsAppAdapter

_ADAPTERS = {
    MetaWhatsAppAdapter.provider_name: MetaWhatsAppAdapter,
    OpenAICompatibleAdapter.provider_name: OpenAICompatibleAdapter,
}


def get_adapter(provider):
    adapter = _ADAPTERS.get(provider)
    if adapter is None:
        raise ValueError("No adapter is registered for this provider.")
    return adapter()
