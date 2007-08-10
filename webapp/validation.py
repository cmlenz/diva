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

"""Data conversion and validation tools.

Assume the following raw input data, which may for example come from the body
of a POST request, which basically represents a flat dictionary:

>>> data = {
...    'people[0][name]': 'Johnny Depp', 'people[0][age]': '42',
...    'people[1][name]': 'Anna Nicole Smith', 'people[1][age]': '23',
... }

Decoding this data will produce a properly nested structure of dictionaries and
lists:

>>> data = decode(data)
>>> data
{'people': [{'age': '42', 'name': 'Johnny Depp'}, {'age': '23', 'name': 'Anna Nicole Smith'}]}

Note though that neither validation nor data type conversions have been
performed. That is the responsibility of the validators:

>>> validator = DictValidator(people=ListValidator(DictValidator(
...     name=TextValidator(),
...     age=IntValidator()
... )))
>>> validator(data)
{'people': [{'age': 42, 'name': u'Johnny Depp'}, {'age': 23, 'name': u'Anna Nicole Smith'}]}

Here, type conversions have been applied.

>>> validator(decode({'people[0][age]': 'forty-two'}))
Traceback (most recent call last):
  ...
ValidationErrors: Please enter a whole number.

And here, an exception was raised because we passed in a value that can't be
converted to an integer.
"""

import re
import sys

from webapp.i18n import gettext, ngettext

__all__ = ['decode', 'encode', 'BoolValidator', 'DictValidator', 'IntValidator',
           'ListValidator', 'TextValidator']
__docformat__ = 'restructuredtext en'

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

    def unpack(self, prefix=''):
        return self.args[0]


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
            ValidationError.__init__(self, '%d errors' % len(errors))
            self.errors = errors

        def __str__(self):
            return ', '.join([str(e) for e in self.errors.values()])

        def unpack(self):
            return dict([(k, v.unpack()) for k, v in self.errors.items()])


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
            ValidationError.__init__(self, '%d errors' % len(errors))
            self.errors = errors

        def __str__(self):
            return ', '.join([str(e) for e in self.errors])

        def unpack(self):
            return [e.unpack() for e in self.errors]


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

    def __init__(self, required=False, min_length=None, max_length=None,
                 pattern=None):
        self.required = required
        self.min_length = min_length
        self.max_length = max_length
        if isinstance(pattern, basestring):
            pattern = re.compile(pattern)
        self.pattern = pattern

    def __call__(self, string):
        string = unicode(string)
        if self.required and not string:
            raise ValidationError(gettext('This field is required.'))
        if self.min_length is not None and len(string) < self.min_length:
            raise ValidationError(
                ngettext('Please enter at least %(num)s character.',
                         'Please enter at least %(num)s characters.',
                         self.min_length)
            )
        if self.max_length is not None and len(string) > self.max_length:
            raise ValidationError(
                ngettext('Please enter no more than %(num)s character.',
                         'Please enter no more than %(num)s characters.',
                         self.max_length)
            )
        if self.pattern is not None and not self.pattern.match(string):
            raise ValidationError(
                gettext('Value does not match pattern "%(pattern)s".',
                        pattern=self.pattern.pattern)
            )
        return string


class IntValidator(Validator):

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
                        '%(value)s.', value=self.min_value)
            )

        return int(value)


class BoolValidator(Validator):

    def __call__(self, string):
        return bool(string)
