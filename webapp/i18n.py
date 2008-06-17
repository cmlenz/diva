# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

from gettext import NullTranslations
import logging
import os

from babel import Locale, UnknownLocaleError
from babel.support import Format, LazyProxy, Translations, UTC

from webapp import app
from webapp.server import watch_file
from webapp.utils import builtin_resource

__all__ = ['locale', '_', 'N_', 'gettext', 'gettext_noop', 'ngettext',
           'ngettext_noop']

log = logging.getLogger('webapp.i18n')

BUILTIN_LOCALES_DIR = builtin_resource('locales')
NULL_TRANSLATIONS = NullTranslations()

def gettext(message, **kwargs):
    def _gettext():
        if hasattr(app, 'ctxt') and hasattr(app.ctxt, 'translations'):
            trans = app.ctxt.translations.ugettext(message)
        else:
            trans = NULL_TRANSLATIONS.ugettext(message)
        if kwargs:
            trans %= kwargs
        return trans
    if hasattr(app, 'ctxt') and hasattr(app.ctxt, 'locale'):
        return _gettext()
    return LazyProxy(_gettext)
_ = gettext

def gettext_noop(message, **kwargs):
    retval = message
    if kwargs:
        retval %= kwargs
    return retval
N_ = gettext_noop

def ngettext(singular, plural, num, **kwargs):
    def _ngettext():
        if hasattr(app, 'ctxt') and hasattr(app.ctxt, 'translations'):
            trans = app.ctxt.translations.ungettext(singular, plural, num)
        else:
            trans = NULL_TRANSLATIONS.ungettext(singular, plural, num)
        if kwargs:
            trans %= kwargs
        return trans
    kwargs.setdefault('num', num)
    if hasattr(app, 'ctxt') and hasattr(app.ctxt, 'locale'):
        return _ngettext()
    return LazyProxy(_ngettext)

def ngettext_noop(singular, plural, num, **kwargs):
    if num == 1:
        retval = singular
    else:
        retval = plural
    if kwargs:
        retval %= kwargs
    return retval

def l10n_filter(request, response, chain):
    if app.locales_dir:
        locale = Locale.negotiate(request.accept_language.best_matches(),
                                  os.listdir(app.locales_dir), '-')
        if not locale:
            locale = Locale.default('LC_ALL')
            log.debug('Falling back to locale "%s"', locale)
        else:
            log.debug('Using requested locale "%s"', locale)
        translations = \
            Translations.load(BUILTIN_LOCALES_DIR, locale, 'messages').merge(
                Translations.load(app.locales_dir, locale, 'messages')
            )
        for filename in translations.files:
            watch_file(filename)
    else:
        try:
            locale = app.config.get('locale')
            if locale:
                locale = Locale.parse(locale)
            else:
                locale = Locale.default('LC_ALL')
        except UnknownLocaleError:
            locale = Locale('en')
        translations = NULL_TRANSLATIONS

    app.ctxt.locale = locale
    app.ctxt.translations = translations

    try:
        return chain.next()(request, response, chain)
    finally:
        if hasattr(app.ctxt, 'context'):
            zonename = app.config.get('timezone', 'UTC')
            try:
                from pytz import timezone
                tzinfo = timezone(zonename)
            except ImportError:
                tzinfo = UTC
            log.debug('Using timezone %r', tzinfo)
            app.ctxt.context['format'] = Format(locale, tzinfo=tzinfo)
