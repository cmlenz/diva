# Initial database schema

from elixir import *


class Movie(Entity):
    has_field('title', String(30))
    has_field('year', Integer)
    has_field('description', String)
    belongs_to('genre', of_kind='Genre')


class Genre(Entity):
    has_field('name', String(15))
    has_many('movies', of_kind='Movie')


def upgrade():
    Movie.table.create()
    Genre.table.create()

def downgrade():
    Genre.table.drop()
    Movie.table.drop()
