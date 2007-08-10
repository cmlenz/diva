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

"""Support for database-backed sessions."""

from datetime import datetime, timedelta
import logging
from md5 import md5
from random import random
from UserDict import DictMixin
from warnings import warn

from elixir import Entity, has_field, using_options
from sqlalchemy import DateTime, PickleType, String

from webapp import config
from webapp.database import db

__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.session')


class Session(Entity):
    """Representation of a session in the database."""
    has_field('key', String, index=True, primary_key=True)
    has_field('data', PickleType())
    has_field('created', DateTime, default=datetime.now)
    has_field('updated', DateTime, default=datetime.now, onupdate=datetime.now)

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.key)


class SessionProxy(object, DictMixin):

    def __init__(self, key=None):
        self.key = key
        self.is_new = True
        self._session = None
        self._data = None

    def __contains__(self, key):
        return key in self.data

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def __delitem__(self, key):
        del self.data[key]

    def __iter__(self):
        return iter(self.data)

    def __len__(self):
        return len(self.data)

    def keys(self):
        return self.data.keys()

    def items(self):
        return self.data.items()

    def get(self, key, default=None):
        return self.data.get(key, default)

    @property
    def data(self):
        if self._data is None:
            self._session = Session.get(self.key)
            if self._session:
                log.debug('Loading session for key %r', self.key)
                self._data = self._session.data
                self.is_new = False
            else:
                self._data = {}
        return self._data

    @property
    def created(self):
        if self._session:
            return self._session.created
        return None

    @property
    def updated(self):
        if self._session:
            return self._session.created
        return None


def purge(max_age=timedelta(hours=1)):
    expired = datetime.now() - max_age
    count = 0
    for session in Session.select(Session.c.updated < expired):
        session.delete()
        count += 1
    db.flush()
    return count

def session_filter(request, response, chain):
    if not Session.table.exists():
        warn('Session table does not exist in database. Sessions are disabled.')
        return chain.next()(request, response, chain)

    key = request.cookies.get('session_key')
    request.session = SessionProxy(key)

    retval = chain.next()(request, response, chain)

    if key:
        proxy = request.session
        if len(proxy) and proxy.is_new:
            session = Session(key=key, data=proxy.data)
            log.debug('Creating session for key %r', self.key)
        db.flush()
    else:
        if 'secret_key' in config:
            key = md5(str(random()) + config['secret_key']).hexdigest()[:40]
        else:
            log.warn('No secret_key configured. Sessions are disabled')
            return retval

    response.set_cookie('session_key', key)
    return retval
