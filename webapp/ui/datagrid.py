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

"""Convenience classes for presenting a tabular view of a homogeneous sequence
of objects.

For example, assume the following sequence of objects:

>>> class Something(object):
...     def __init__(self, id, name, description):
...         self.id, self.name, self.description = id, name, description
>>> items = [
...     Something(1, 'Foo', 'A foo kind of thing'),
...     Something(2, 'Bar', 'A bar kind of thing')
... ]

>>> SomethingGrid = DataGrid.with_columns('id', 'name', 'description')
>>> grid = SomethingGrid(items)
>>> for row in grid:
...     print ' | '.join([str(cell) for cell in row])
1 | Foo | A foo kind of thing
2 | Bar | A bar kind of thing

>>> print grid[1]['name']
Bar
"""

import logging
from operator import attrgetter

from webapp.ui.paging import Paginator

__all__ = ['DataColumn', 'DataGrid']

log = logging.getLogger('webapp.ui.datagrid')


class DataGridMeta(type):

    def __new__(cls, name, bases, d):
        excluding_columns = []
        for attr, value in d.items():
            if attr == 'excluding':
                if type(value) not in (list, tuple):
                    value = (value,)
                excluding_columns = value

        columns = []
        for base in bases:
            if hasattr(base, 'columns'):
                columns.extend(base.columns)
        for attr, value in d.items():
            if isinstance(value, DataColumn):
                if not value.name:
                    value.name = attr
                render_func = d.get('render_%s' % value.name)
                if render_func:
                    value.render = render_func
                columns.append(value)
                del d[attr]
        columns.sort(key=attrgetter('index'))
        DataColumn._counter = 0

        for idx, column in enumerate(columns):
            if column.name in excluding_columns:
                del columns[idx]
            for other in [c for c in columns[idx + 1:] if c.name == column.name]:
                columns.remove(other)
                columns[idx] = other

        d['columns'] = columns
        return type.__new__(cls, name, bases, d)


class DataColumn(object):

    _counter = 0

    def __init__(self, name=None, label=None, classname=None, header=False):
        self._name = name
        self.label = label
        self.render = self._render
        self.classname = classname
        self.header = header
        self.index = DataColumn._counter
        DataColumn._counter += 1

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.name)

    def _set_name(self, name):
        self._name = name
        if self.label is None:
            self.label = name.capitalize()
    name = property(lambda self: self._name, _set_name)

    def _render(self, grid, obj):
        return unicode(getattr(obj, self.name))


class DataRow(object):

    def __init__(self, item, grid):
        self.grid = grid
        self.item = item

    def __getitem__(self, key):
        __traceback_hide__ = True
        if not isinstance(key, DataColumn):
            for column in self.grid.columns:
                if column.name == key:
                    key = column
                    break
            else:
                raise KeyError(key)
        return key.render(self.grid, self.item)

    def __iter__(self):
        for column in self.grid.columns:
            yield self[column.name]


class DataGrid(Paginator):
    __metaclass__ = DataGridMeta

    def __getitem__(self, index):
        __traceback_hide__ = True
        return DataRow(self.items[index], self)

    def __iter__(self):
        return self.rows

    @property
    def rows(self):
        for item in self.items:
            yield DataRow(item, self)

    @classmethod
    def with_columns(cls, *names):
        d = dict((name, DataColumn()) for name in names)
        return type('AnonymousDataGrid', (cls,), d)
