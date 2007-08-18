# -*- coding: utf-8 -*-

from elixir import *


class Movie(Entity):
    has_field('title', String(30), nullable=False)
    has_field('year', Integer, nullable=False)
    has_field('description', String, nullable=False, default='')
    belongs_to('genre', of_kind='Genre', lazy=False)
    using_options(order_by='title')

    def __repr__(self):
        return '<Movie %r (%d)>' % (self.title, self.year)


class Genre(Entity):
    has_field('name', String(15))
    has_many('movies', of_kind='Movie')
    using_options(order_by='name')

    def __repr__(self):
        return '<Genre %r>' % self.name
