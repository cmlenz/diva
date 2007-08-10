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

import logging

import elixir
from elixir import Entity, has_field, using_options
from elixir.entity import EntityMeta
from paste.httpexceptions import HTTPException
from paste.registry import StackedObjectProxy
from sqlalchemy import create_engine, create_session, Integer

from webapp import app

__all__ = ['db']

log = logging.getLogger('webapp.db')

db = StackedObjectProxy(None, name='Database')

metadata = elixir.metadata
elixir.options_defaults.update(shortnames=True)

def bind_engine(engine):
    """Bind the metadata used by Elixir to the given engine"""
    metadata.connect(engine)
    return elixir.objectstore

def get_engine(db_uri):
    """Retreives the engine for the specified database URI."""
    log.debug('Connecting to database %r', db_uri)
    return create_engine(db_uri, convert_unicode=True)

elixir.objectstore = elixir.Objectstore(
    lambda: create_session(bind_to=app.db_engine)
)


class VersionMeta(EntityMeta):

    def current(cls):
        version = cls.q.selectfirst()
        return version and version.number or 0
    current = property(current)


class Version(Entity):
    """Representation of the version in the database."""
    __metaclass__ = VersionMeta
    has_field('number', Integer, unique=True)

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.number)

    @classmethod
    def decrement(cls):
        version = cls.q.selectfirst()
        if version and version.number:
            version.number -= 1

    @classmethod
    def increment(cls):
        version = cls.q.selectfirst() or cls(number=0)
        version.number += 1


def commit_if_needed(session, txn):
    new, deleted, dirty = session.new, session.deleted, session.dirty
    if new or deleted or dirty:
        log.debug('Commit transaction (new: %r, deleted: %r, dirty: %r)',
                  list(new), list(deleted), list(dirty))
        txn.commit()

def rollback_if_needed(session, txn):
    new, deleted, dirty = session.new, session.deleted, session.dirty
    if new or deleted or dirty:
        log.debug('Rollback transaction (new: %r, deleted: %r, dirty: %r)',
                  list(new), list(deleted), list(dirty))
        txn.rollback()

def txn_filter(request, response, chain):
    session = db._current_obj()
    session.clear()
    txn = session.create_transaction()
    try:
        retval = chain.next()(request, response, chain)
        commit_if_needed(session, txn)
        session.close()
        return retval
    except Exception, e:
        if isinstance(e, HTTPException) and e.code < 400:
            # HTTP redirections etc do not actually indicate an error, so
            # commit away
            commit_if_needed(session, txn)
        else:
            rollback_if_needed(session, txn)
            session.close()
        raise
