# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Support for internationalizing and localizing web applications."""

from gettext import NullTranslations
import logging
import os

from babel import Locale, UnknownLocaleError
from babel.support import Format, LazyProxy, Translations
from babel.util import UTC
from diva import app
from diva.core import register_filter
from diva.server import watch_file
from diva.util import builtin_resource

__all__ = ['locale', '_', 'N_', 'gettext', 'gettext_noop', 'ngettext',
           'ngettext_noop']

log = logging.getLogger('diva.i18n')

BUILTIN_LOCALES_DIR = builtin_resource('locale')
NULL_TRANSLATIONS = NullTranslations()


def gettext(message, **kwargs):
    def _gettext(trans=NULL_TRANSLATIONS):
        if hasattr(app, 'ctxt'):
            trans = getattr(app.ctxt, 'translations', None)
        retval = trans.ugettext(message)
        if kwargs:
            retval %= kwargs
        return retval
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
    def _ngettext(trans=NULL_TRANSLATIONS):
        if hasattr(app, 'ctxt'):
            trans = getattr(app.ctxt, 'translations', None)
        retval = trans.ungettext(singular, plural, num)
        if kwargs:
            retval %= kwargs
        return retval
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


@register_filter('localization', requires='templating')
def l10n_filter(request, response, chain):
    """Request filter that handles locale negotiation and sets up various parts
    of the infrastructure for localization.
    """
    def _get_default_locale():
        try:
            locale = app.config.get('locale')
            if locale:
                return Locale.parse(locale)
            else:
                return Locale.default('LC_ALL')
        except UnknownLocaleError:
            log.warning('Invalid locale configuration', exc_info=True)
            return Locale('en')

    if app.locale_dir:
        # As the application has translations available, do some locale
        # negotiation to determine the best locale to use
        available_translations = [dirname.replace('_', '-') for dirname
                                  in os.listdir(app.locale_dir)]
        locale = Locale.negotiate(request.accept_language.best_matches(),
                                  available_translations, sep='-')
        if not locale:
            locale = _get_default_locale()
        translations = \
            Translations.load(BUILTIN_LOCALES_DIR, locale, 'messages').merge(
                Translations.load(app.locale_dir, locale, 'messages')
            )
        for filename in translations.files:
            watch_file(filename)
    else:
        # No application translations, so just use the default locale
        locale = _get_default_locale()
        translations = NULL_TRANSLATIONS

    app.ctxt.locale = locale
    app.ctxt.translations = translations

    # Determine the default timezone
    tzinfo = app.config.get('timezone', UTC)
    if isinstance(tzinfo, basestring):
        try:
            from pytz import timezone
        except ImportError:
            tzinfo = None
        else:
            tzinfo = timezone(tzinfo)

    app.ctxt.timezone = tzinfo

    try:
        return chain.next()(request, response, chain)
    finally:
        if hasattr(app.ctxt, 'context'):
            locale = app.ctxt.locale
            tzinfo = app.ctxt.timezone # might have been changed
            log.debug('Using %r and timezone %r', locale, tzinfo)
            app.ctxt.context['format'] = Format(locale, tzinfo=tzinfo)
            app.ctxt.context['locale'] = locale
            app.ctxt.context['timezone'] = tzinfo
