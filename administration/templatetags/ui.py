from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def nav_active(context, *prefixes):
    """Renvoie 'active' si la vue courante commence par l'un des préfixes donnés.

    Ex. : {% nav_active 'administration:ecole' %} est actif sur toutes les vues
    administration:ecole_*.
    """
    request = context.get('request')
    match = getattr(request, 'resolver_match', None)
    view_name = getattr(match, 'view_name', '') or ''
    return 'active' if any(view_name.startswith(p) for p in prefixes) else ''


@register.filter
def initiales(texte):
    """« Awa Ndiaye » -> « AN »."""
    mots = [m for m in str(texte or '').replace('-', ' ').split() if m]
    return ''.join(m[0] for m in mots[:2]).upper() or '?'


@register.simple_tag(takes_context=True)
def querystring(context, **kwargs):
    """Reprend les paramètres GET actuels en remplaçant ceux fournis (pagination + filtres)."""
    request = context.get('request')
    params = request.GET.copy() if request else {}
    for cle, valeur in kwargs.items():
        if valeur in (None, ''):
            params.pop(cle, None)
        else:
            params[cle] = valeur
    encoded = params.urlencode()
    return f'?{encoded}' if encoded else '?'
