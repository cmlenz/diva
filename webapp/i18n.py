# -*- coding: utf-8 -*-
#
# Copyright (C) 2007 Edgewall Software
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution. The terms
# are also available at http://webapp.edgewall.org/wiki/License.
#
# This software consists of voluntary contributions made by many
# individuals. For the exact contribution history, see the revision
# history and logs, available at http://webapp.edgewall.org/log/.

from gettext import NullTranslations
import logging
import os
from pkg_resources import resource_filename

from babel import Locale
from babel.support import Format, LazyProxy, Translations
from paste.registry import StackedObjectProxy

from webapp import app, config
from webapp.http import request
from webapp.utils import partial, relpath

__all__ = ['locale', '_', 'gettext', 'ngettext']

log = logging.getLogger('webapp.i18n')

locale = StackedObjectProxy(None, name='Locale')

translations = StackedObjectProxy(NullTranslations(), name='Translations')

def gettext(message, **kwargs):
    def _gettext():
        trans = translations.ugettext(message)
        if kwargs:
            trans %= kwargs
        return trans
    if request:
        return _gettext()
    return LazyProxy(_gettext)
_ = gettext

def ngettext(singular, plural, num, kwargs):
    def _ngettext():
        trans = translations.ungettext(singular, plural, num)
        if kwargs:
            trans %= kwargs
        return trans
    if request:
        return _ngettext()
    return LazyProxy(_ngettext)

BUILTIN_LOCALES_DIR = resource_filename(__name__, 'locales')

def l10n_filter(request, response, chain):
    import __builtin__

    registry = request.environ['paste.registry']
    if app.locales_dir:
        locale_ = Locale.negotiate(request.languages,
                                   os.listdir(app.locales_dir), '-')
        if not locale_:
            locale_ = Locale.default('LC_ALL')
            log.debug('Falling back to locale "%s"', locale_)
        else:
            log.debug('Using requested locale "%s"', locale_)
        registry.register(translations,
            Translations.load(BUILTIN_LOCALES_DIR, locale_, 'messages').merge(
                Translations.load(app.locales_dir, locale_, 'messages')
            )
        )
    else:
        locale_ = Locale.default('LC_ALL')

    __builtin__.__dict__['_'] = translations.ugettext
    registry.register(locale, locale_)

    try:
        return chain.next()(request, response, chain)
    finally:
        from webapp.templating import context
        if context:
            context.frames[-1].update({'format': Format(locale_)})
