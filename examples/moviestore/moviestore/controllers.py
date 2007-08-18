# -*- coding: utf-8 -*-

from webapp import log
from webapp.forms import Form, ValidationError
from webapp.http import abort
from webapp.i18n import gettext
from webapp.security import require
from webapp.routing import path_to, redirect_to
from webapp.templating import output, render
from webapp.ui import flash, DataGrid, DataColumn

from genshi.builder import tag

from moviestore.models import Movie, Genre


class MovieForm(Form.for_entity(Movie)):
    """Form for adding and modifying movies."""

    def validate_year(self, data):
        year = data['year']
        if year and year < 1910:
            raise ValidationError('There were no movies back in %04d' %
                                  data['year'])


class MovieGrid(DataGrid):
    """Data grid for movies."""

    title = DataColumn(label=gettext('Title'), header=True)
    year = DataColumn(label=gettext('Year'))
    genre = DataColumn(label=gettext('Genre'))

    def render_title(self, movie):
        return tag.a(href=path_to(view, movie.id))(movie.title)

    def render_genre(self, movie):
        return movie.genre and movie.genre.name or ''


@output('index.html')
def index(request, response, page=1):
    """Start page that lists all the movies in the database."""
    log.info('Display page %s of movie index', page)
    movies = Movie.q.order_by(Movie.c.year)
    return render(movies=MovieGrid(movies, page=int(page)))

@output('detail.html')
def view(request, response, id):
    """Movie details page."""
    log.info('Display details for movie %d', id)
    movie = Movie.q.get(id) or abort(404)
    return render(movie=movie, test={'foo': 42})

@require(role='admin')
@output('delete.html')
def delete(request, response, id):
    """Confirmation page for removing movies."""
    movie = Movie.get(id) or abort(404)

    if request.method == 'POST':
        if 'cancel' in request.POST:
            redirect_to(view, movie.id)
        movie.delete()
        flash['info'] = _('The movie was successfully deleted')
        redirect_to(index)

    return render(movie=movie)

@require(role='admin')
@output('edit.html')
def edit(request, response, id=None):
    """Form for adding and modifying movies."""
    errors = {}
    if id is not None:
        movie = Movie.q.get(id) or abort(404)
    else:
        movie = None

    form = MovieForm(movie)
    if request.method == 'POST':
        if 'cancel' in request.POST:
            if movie:
                redirect_to(view, movie.id)
            else:
                redirect_to(index)
        if form.validate(request):
            if not id:
                movie = Movie()
            form.update(movie)
            flash['info'] = _('The movie was successfully saved')
            redirect_to(view, movie.id)

    return render(movie=movie, genres=Genre.q, errors=form.errors)
