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

"""Utilities for HTML form processing."""

from cgi import parse_header
import logging
from md5 import md5
from random import random
from types import FunctionType

from genshi.builder import tag
from genshi.core import START
from genshi.filters import HTMLFormFiller, Transformer
from paste.registry import StackedObjectProxy
from sqlalchemy import types

from webapp.http import abort
from webapp.validation import decode, encode, BoolValidator, DictValidator, \
                              IntValidator, TextValidator, Validator, \
                              ValidationError

__all__ = ['Form']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.forms')

forms = StackedObjectProxy([], name='Forms')


class FormMeta(type):

    def __new__(cls, name, bases, d):
        validate_functions = []
        for base in bases:
            if hasattr(base, '_validate_functions'):
                validate_functions.extend(base._validate_functions)

        optional_fields = []
        excluding_fields = []
        for attr, value in d.items():
            if attr == 'excluding':
                if type(value) not in (list, tuple):
                    value = (value,)
                excluding_fields = value
            elif attr == 'optional':
                if type(value) not in (list, tuple):
                    value = (value,)
                optional_fields = value
            if type(value) is FunctionType and attr.startswith('validate_'):
                validate_functions.append(value)

        validators = {}
        for base in bases:
            if hasattr(base, '_validator'):
                validators.update(base._validator.validators)
        for attr, value in d.items():
            if isinstance(value, Validator):
                validators[attr] = value

        for name, validator in validators.items():
            if name in excluding_fields:
                del validators[name]
            elif name in optional_fields:
                validators[name].required = False

        d['_validator'] = DictValidator(**validators)
        d['_validate_functions'] = validate_functions

        return type.__new__(cls, name, bases, d)


class Form(object):
    __metaclass__ = FormMeta

    def __init__(self, id=None, name=None, defaults=None):
        self.id = id
        self.name = name
        self._data = defaults or {}
        self.errors = {}
        forms.append(self)

    def __contains__(self, name):
        return name in self._data

    def __iter__(self):
        return iter(self._data)

    def __delitem__(self, name):
        if name in self._data:
            del self._data[name]

    def __getitem__(self, name):
        return self._data.get(name)

    def __setitem__(self, name, value):
        self._data[name] = value

    @classmethod
    def for_entity(cls, entity):
        """Dynamically create a `Form` subclass for a given entity class.
    
        :param entity_class: the `Entity` class to create a form for
        """
        d = {}
        for column in entity.c:
            if isinstance(column.type, types.Integer):
                if column.primary_key and column.autoincrement:
                    continue
                d[column.name] = IntValidator(required=not column.nullable)
            elif isinstance(column.type, types.Boolean):
                d[column.name] = BoolValidator()
            else:
                d[column.name] = TextValidator(required=not column.nullable)

        def __init__(self, *entity, **kwargs):
            """Override the default `__init__` method so that the entity
            instance can be passed in directly to fill the form.
            """
            cls.__init__(self, **kwargs)
            if entity and entity[0] is not None:
                for name in self._validator.validators:
                    self._data.setdefault(name, getattr(entity[0], name))

        def update(self, entity):
            """Update the entity from the form data."""
            for name, value in self._data.items():
                if value != getattr(entity, name):
                    setattr(entity, name, value)

        d.update(__init__=__init__, update=update)

        return type('%sForm' % entity.__name__, (cls,), d)

    def validate(self, request):
        data = decode(request.POST)
        errors = {}
        try:
            data = self._validator(data)
            for f in self._validate_functions:
                f(self, data)
        except ValidationError, e:
            errors = e.unpack()
            log.debug('Validation failed: %r', errors)
        self._data = data
        self.errors = errors
        return not errors


def form_filter(request, response, chain):
    if 'form_token' in request.cookies:
        expected = request.cookies['form_token']
    else:
        expected = md5(str(random())).hexdigest()[:24]
        response.set_cookie('form_token', expected)

    if request.method == 'POST':
        mimetype = request.headers.get('Content-Type')
        if mimetype:
            mimetype, _ = parse_header(mimetype)
        if mimetype in ('application/x-www-form-urlencoded',
                        'multipart/form-data'):
            actual = request.POST.get('__token__')
            if actual != expected:
                abort(403, _('Missing or invalid form token. '
                             'Are cookies enabled?'))

    registry = request.environ['paste.registry']
    registry.register(forms, [])

    stream = chain.next()(request, response, chain)

    mimetype = response.headers['Content-Type'].split(';')[0].strip()
    if mimetype in ('application/xhtml+xml', 'text/html'):
        for form in forms:
            stream |= HTMLFormFiller(name=form.name, id=form.id,
                                     data=encode(form._data))
        stream |= Transformer('.//form[@method="post"]').prepend(tag.div(
            tag.input(type='hidden', name='__token__', value=expected),
            style='display: none'
        ))

    return stream
