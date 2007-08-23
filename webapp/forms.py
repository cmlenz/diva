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

"""Tools for form processing, data conversion and validation.

Assume the following raw input data, which may for example come from the body
of a POST request, which basically represents a flat dictionary:

>>> data = {
...    'people[0][name]': 'johnny', 'people[0][age]': '42',
...    'people[1][name]': 'anna', 'people[1][age]': '23',
... }

Decoding this data will produce a properly nested structure of dictionaries and
lists:

>>> data = decode(data)
>>> data
{'people': [{'age': '42', 'name': 'johnny'}, {'age': '23', 'name': 'anna'}]}

Note though that neither validation nor data type conversions have been
performed. That is the responsibility of the validators:

>>> validate = DictValidator(people=ListValidator(DictValidator(
...     name=TextValidator(),
...     age=IntValidator()
... )))
>>> validate(data)
{'people': [{'age': 42, 'name': u'johnny'}, {'age': 23, 'name': u'anna'}]}

You can see that type conversions have been applied as requested.

If invalid data is encountered, a `ValidationError` will be raised:

>>> validate(decode({'people[0][age]': 'forty-two'}))
Traceback (most recent call last):
  ...
ValidationErrors: 1 error

To get useful information out of such an exception, it needs to be "unpacked":

>>> try:
...     validate(decode({'people[0][age]': 'forty-two'}))
... except ValidationError, e:
...     print e.unpack()
{'people': [{'age': ['Please enter a whole number.']}]}

The structure of the unpacked errors mirrors that of the decoded data and the
validators, using nested dictionary and lists.

On top of validators, there's a third abstraction layer: the `Form` class. The
example given above could also be defined and used as follows:

>>> class PeopleForm(Form):
...     people = [{
...         'name': TextValidator(),
...         'age': IntValidator()
...     }]

>>> form = PeopleForm()
>>> form.validate(data)
True
>>> form['people']
[{'age': 42, 'name': u'johnny'}, {'age': 23, 'name': u'anna'}]
"""

from cgi import parse_header
import logging
from md5 import md5
from random import random
import re
from types import FunctionType

from genshi.builder import tag
from genshi.core import START
from genshi.filters import HTMLFormFiller, Transformer
from paste.registry import StackedObjectProxy
from sqlalchemy import types

from webapp.http import abort
from webapp.i18n import gettext, ngettext

__all__ = ['Form', 'BoolValidator', 'DictValidator', 'IntValidator',
           'ListValidator', 'TextValidator', 'decode', 'encode']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.forms')

forms = StackedObjectProxy([], name='Forms')


_decode = re.compile(r'\[(\w+)\]').findall

def decode(data):
    """Decodes the flat dictionary d into a nested structure.

    >>> decode({'foo': 'bar'})
    {'foo': 'bar'}

    >>> decode({'foo[0]': 'bar', 'foo[1]': 'baz'})
    {'foo': ['bar', 'baz']}

    >>> data = decode({'foo[bar]': '1', 'foo[baz]': '2'})
    >>> assert data == {'foo': {'bar': '1', 'baz': '2'}}

    >>> decode({'foo[bar][0]': 'baz', 'foo[bar][1]': 'buzz'})
    {'foo': {'bar': ['baz', 'buzz']}}

    >>> decode({'foo[0][bar]': '23', 'foo[1][baz]': '42'})
    {'foo': [{'bar': '23'}, {'baz': '42'}]}

    >>> decode({'foo[0][0]': '23', 'foo[0][1]': '42'})
    {'foo': [['23', '42']]}

    >>> decode({'foo': ['23', '42']})
    {'foo': ['23', '42']}
    """
    result = {}
    lists = []

    for key, value in data.items():
        pos = key.find('[')
        if pos == -1:
            result[key] = value
        else:
            names = [key[:pos]] + _decode(key[pos:])
            container = result
            end = len(names) - 1
            for idx in range(end):
                curname = names[idx]
                if curname not in container:
                    nextname = names[idx + 1]
                    container[curname] = {}
                    if nextname.isdigit():
                        container[curname]['__list__'] = True
                container = container[curname]
            container[names[-1]] = value

    def _convert(data):
        if type(data) is dict:
            if '__list__' in data:
                del data['__list__']
                data = [_convert(v) for k, v in sorted(data.items())]
            else:
                data = dict((k, _convert(v)) for k, v in data.items())
        return data

    return _convert(result)

def encode(data):
    """Encodes a nested structure into a flat dictionary.
    
    >>> encode({'foo': 'bar'})
    {'foo': 'bar'}
    
    >>> encode({'foo': ['bar', 'baz']})
    {'foo[0]': 'bar', 'foo[1]': 'baz'}
    
    >>> encode({'foo': [{'bar': '42', 'baz': '43'}]})
    {'foo[0][baz]': '43', 'foo[0][bar]': '42'}
    """
    def _encode(data=data, prefix='', result={}):
        if isinstance(data, dict):
            for key, value in data.items():
                if key is None:
                    name = prefix
                elif not prefix:
                    name = key
                else:
                    name = "%s[%s]" % (prefix, key)
                _encode(value, name, result)
        elif isinstance(data, list):
            for i in range(len(data)):
                _encode(data[i], "%s[%d]" % (prefix, i), result=result)
        else:
            result[prefix] = data
        return result
    return _encode()


class ValidationError(Exception):
    """Exception raised when invalid data is encountered."""

    def unpack(self, key=None):
        return {key: [self.args[0]]}


class Validator(object):
    """Abstract validator base class."""

    def __call__(self, string):
        return unicode(string)


class DictValidator(Validator):
    """Apply a set of validators to a dictionary of values.
    
    >>> validator = DictValidator(name=TextValidator(), age=IntValidator())
    >>> validator({'name': u'John Doe', 'age': u'42'})
    {'age': 42, 'name': u'John Doe'}
    """

    class ValidationErrors(ValidationError):

        def __init__(self, errors):
            ValidationError.__init__(self, '%d error%s' % (
                len(errors), len(errors) != 1 and 's' or ''
            ))
            self.errors = errors

        def __unicode__(self):
            return ', '.join([str(e) for e in self.errors.values()])

        def unpack(self, key=None):
            retval = {}
            for name, error in self.errors.items():
                retval.update(error.unpack(key=name))
            return retval


    def __init__(self, **validators):
        self.validators = validators

    def __call__(self, string):
        errors = {}
        result = {}
        for name, validator in self.validators.items():
            try:
                result[name] = validator(string.get(name, ''))
            except ValidationError, e:
                errors[name] = e
        if errors:
            raise self.ValidationErrors(errors)
        return result

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.validators)


class ListValidator(Validator):
    """Apply a single validator to a sequence of values.
    
    >>> validator = ListValidator(IntValidator())
    >>> validator([u'1', u'2', u'3'])
    [1, 2, 3]
    """

    class ValidationErrors(ValidationError):

        def __init__(self, errors):
            ValidationError.__init__(self, '%d error%s' % (
                len(errors), len(errors) != 1 and 's' or ''
            ))
            self.errors = errors

        def __unicode__(self):
            return ', '.join([str(e) for e in self.errors])

        def unpack(self, key=None):
            return {key: [e.unpack() for e in self.errors]}


    def __init__(self, validator, min_size=None, max_size=None):
        self.validator = validator
        self.min_size = min_size
        self.max_size = max_size

    def __call__(self, string):
        errors = []
        if self.min_size is not None and len(string) < self.min_size:
            errors.append(ValidationError(
                ngettext('Please provide at least %(num)s item.',
                         'Please provide at least %(num)s items.',
                         self.min_size)
            ))
        if self.max_size is not None and len(string) > self.max_size:
            errors.append(ValidationError(
                ngettext('Please provide no more than %(num)s item.',
                         'Please provide no more than %(num)s items.',
                         self.max_size)
            ))
        result = []
        for item in string:
            try:
                result.append(self.validator(item))
            except ValidationError, e:
                errors.append(e)
        if errors:
            raise self.ValidationErrors(errors)
        return result

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.validator)


class TextValidator(Validator):
    """Validator for strings.
    
    >>> validator = TextValidator(required=True, min_length=6)
    >>> validator('foo bar')
    u'foo bar'
    >>> validator('')
    Traceback (most recent call last):
      ...
    ValidationError: This field is required.
    
    You can also specify a regular expression that the content must match using
    the `pattern` parameter:
    
    >>> validator = TextValidator(pattern=r'\w+')
    >>> validator('foo bar')
    Traceback (most recent call last):
      ...
    ValidationError: The value does not match pattern "^\w+$".
    
    Because displaying regular expression patterns to the user is ugly almost
    always unhelpful, you can specify a custom error message that should be
    used when the pattern does not match:
    
    >>> validator = TextValidator(pattern=r'\w+',
    ...                           message='Only letters allowed here.')
    >>> validator('foo bar')
    Traceback (most recent call last):
      ...
    ValidationError: Only letters allowed here.
    """

    def __init__(self, required=False, min_length=None, max_length=None,
                 pattern=None, message=None):
        self.required = required
        self.min_length = min_length
        self.max_length = max_length
        if isinstance(pattern, basestring):
            pattern = re.compile('^%s$' % pattern)
        self.pattern = pattern
        if pattern and not message:
            message = gettext('The value does not match pattern "%(pattern)s".',
                              pattern=pattern.pattern)
        self.message = message

    def __call__(self, string):
        string = unicode(string)
        if self.required and not string:
            raise ValidationError(gettext('This field is required.'))
        if self.min_length is not None and len(string) < self.min_length:
            raise ValidationError(
                ngettext('Please enter at least %(num)d character.',
                         'Please enter at least %(num)d characters.',
                         self.min_length)
            )
        if self.max_length is not None and len(string) > self.max_length:
            raise ValidationError(
                ngettext('Please enter no more than %(num)d character.',
                         'Please enter no more than %(num)d characters.',
                         self.max_length)
            )
        if self.pattern is not None and not self.pattern.match(string):
            raise ValidationError(self.message)
        return string


class IntValidator(Validator):
    """Validator for integers.
    
    >>> validator = IntValidator(min_value=0, max_value=99)
    >>> validator('13')
    13
    
    >>> validator('thirteen')
    Traceback (most recent call last):
      ...
    ValidationError: Please enter a whole number.
    
    >>> validator('193')
    Traceback (most recent call last):
      ...
    ValidationError: Ensure this value is less than or equal to 99.
    """

    def __init__(self, required=False, min_value=None, max_value=None):
        self.required = required
        self.min_value = min_value
        self.max_value = max_value

    def __call__(self, string):
        if not string:
            if self.required:
                raise ValidationError(gettext('This field is required.'))
            return None
        try:
            value = int(string)
        except ValueError:
            raise ValidationError(gettext('Please enter a whole number.'))

        if self.min_value is not None and value < self.min_value:
            raise ValidationError(
                gettext('Ensure this value is greater than or equal to '
                        '%(value)s.', value=self.min_value)
            )
        if self.max_value is not None and value > self.max_value:
            raise ValidationError(
                gettext('Ensure this value is less than or equal to '
                        '%(value)s.', value=self.max_value)
            )

        return int(value)


class BoolValidator(Validator):
    """Validator for boolean values.
    
    >>> validator = BoolValidator()
    >>> validator('1')
    True
    
    >>> validator = BoolValidator()
    >>> validator('')
    False
    """

    def __call__(self, string):
        return bool(string)


class FormMeta(type):
    """Meta class for forms."""

    def __new__(cls, name, bases, d):
        validators = {}
        validate_functions = []

        for base in bases:
            if hasattr(base, '_validator'):
                validators.update(base._validator.validators)
            if hasattr(base, '_validators'):
                validate_functions.extend(base._validators)

        def _walk(obj):
            if isinstance(obj, Validator):
                return obj
            elif isinstance(obj, dict):
                retval = {}
                for key, value in obj.items():
                    validator = _walk(value)
                    if validator:
                        retval[key] = validator
                if retval:
                    return DictValidator(**retval)
            elif isinstance(obj, list) and len(obj) == 1:
                validator = _walk(obj[0])
                if validator:
                    return ListValidator(validator)

        for key, value in d.items():
            if type(value) is FunctionType and key.startswith('validate_'):
                validate_functions.append(value)
            else:
                validator = _walk(value)
                if validator:
                    validators[key] = validator

        d['_validator'] = DictValidator(**validators)
        d['_validators'] = validate_functions

        return type.__new__(cls, name, bases, d)


class Form(object):
    """Form base class.
    
    >>> class PersonForm(Form):
    ...     name = TextValidator(required=True)
    ...     age = IntValidator()
    
    >>> form = PersonForm()
    >>> form.validate({'name': 'johnny', 'age': '42'})
    True
    >>> form['name']
    u'johnny'
    >>> form['age']
    42
    
    Let's cause a simple validation error:
    
    >>> form = PersonForm()
    >>> form.validate({'name': '', 'age': 'fourty-two'})
    False
    >>> form.errors
    {'age': ['Please enter a whole number.'], 'name': ['This field is required.']}
    
    You can also add custom validation routines independent of individual
    fields, by adding methods that start with the prefix ``validate_``, and
    take the data dictionary as argument. For example:
    
    >>> class PersonForm(Form):
    ...     name = TextValidator(required=True)
    ...     age = IntValidator()
    ... 
    ...     def validate_name_alpha(self, data):
    ...         if not data['name'].isalpha():
    ...             raise ValidationError('The value must only contain letters')
    
    >>> form = PersonForm()
    >>> form.validate({'name': 'mr.t', 'age': '42'})
    False
    >>> form.errors
    {None: ['The value must only contain letters']}
    
    Note that validation errors that are not related to a specific field can be
    found under the key `None` of the errors dictionary.
    """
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
    def add_validator(cls, validator, name=None):
        if name:
            cls._validator.validators[name] = validator
        else:
            cls._validators.append(validator)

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
                required = not column.nullable and column.default is None
                d[column.name] = IntValidator(required=required)
            elif isinstance(column.type, types.Boolean):
                d[column.name] = BoolValidator()
            else:
                required = not column.nullable and column.default is None
                d[column.name] = TextValidator(required=required)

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
        data = self._data.copy()
        data.update(decode(request.POST))
        errors = {}
        try:
            data = self._validator(data)
            for f in self._validators:
                f(self, data)
        except ValidationError, e:
            log.debug('Validation failed: %r', errors)
            errors = e.unpack()
        self._data.update(data)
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
