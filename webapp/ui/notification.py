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

"""Provides support for cookie-based status notifications between requests."""

from datetime import datetime, timedelta
import logging
from UserDict import DictMixin

from webapp import app
from webapp.utils import http_date

__all__ = ['flash']
__docstring__ = 'restructredtext en'

log = logging.getLogger('webapp.ui.notification')

DEFAULT_TIMEOUT = timedelta(hours=1)
"""The default expiration time for notification cookies."""


class Notifications(DictMixin):
    """Implements the dictionary interface to notifications."""

    def __contains__(self, name):
        """Return whether there's a notification of the given name.
        
        :param name: the name of the notification
        """
        value = app.ctxt.request.cookies.get(self._cookie_name(name))

    def __delitem__(self, name):
        """Delete the notification with the specified name.
        
        Note that this does not check whether such a cookie exists, it blindly
        instructs to browser to delete the cookie. You should use the `pop`
        method if you would like to avoid this.
        
        :param name: the name of the notification
        """
        app.ctxt.response.delete_cookie(self._cookie_name(name))

    def __getitem__(self, name):
        """Return the notification with the given name.
        
        :param name: the name of the notification
        :return: the notification string, or ``None`` if no such notification
                 can be found
        """
        value = app.ctxt.request.cookies.get(self._cookie_name(name))
        if value is not None:
            app.ctxt.response.delete_cookie(self._cookie_name(name))
        return value

    def __iter__(self):
        """Iterate over the names of any current notifications."""
        for cookie_name in app.ctxt.request.cookies:
            if cookie_name.startswith('flash_'):
                yield cookie_name[6:]

    def __setitem__(self, name, value):
        """Adds a new notification string, potentially replacing an already
        existing notification with the same name.
        
        :param name: the name of the notification
        :param value: the notification message itself
        """
        self.set(name, value)

    def keys(self):
        return list(iter(self))

    def pop(self, name, default=None):
        """Return the notification with the given name, and also delete it so
        it will no longer be present on the next request.
        
        :param name: the name of the notification
        :param default: a default value if no such notification is found
        :return: the notification string, or the provided `default` value
        """
        value = self[name]
        if value is not None:
            del self[name]
            return value
        else:
            return value

    def set(self, name, value, timeout=DEFAULT_TIMEOUT):
        """Adds a new notification string, potentially replacing an already
        existing notification with the same name.
        
        :param name: the name of the notification
        :param value: the notification message itself
        :param timeout: the expiration time for the notification cookie
        """
        log.debug('Set message %r to %r', name, value)
        expires = datetime.utcnow() + timeout
        app.ctxt.response.set_cookie(self._cookie_name(name), value,
                                     expires=http_date(expires))

    def _cookie_name(self, name):
        return 'flash_%s' % name


flash = Notifications()
"""The global `flash` object provides a dictionary-like interface to all
notifications associated with the current session.
"""
