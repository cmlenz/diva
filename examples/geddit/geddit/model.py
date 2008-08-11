# -*- coding: utf-8 -*-

from time import time as now

from diva import app
from diva.auth import Principal


class Link(object):

    def __init__(self, username, title, url, time=None, id=None):
        self.username = username
        self.title = title
        self.url = url
        self.time = time or int(now())
        self.id = id
        self._comments = None

    @classmethod
    def all(cls):
        for row in app.db.execute('SELECT id, username, title, url, time '
                                  'FROM link ORDER BY time DESC'):
            yield cls(row[1], row[2], row[3], row[4], id=row[0])

    @property
    def comments(self):
        if self._comments is None:
            self._comments = []
            rows = app.db.execute('SELECT id, username, content, time '
                                  'FROM comment WHERE link_id=?',
                                  [self.id])
            for row in rows:
                comment = Comment(row[1], row[2], row[3], link_id=self.id,
                                  id=row[0])
                self._comments.append(comment)
        return self._comments

    @classmethod
    def get(cls, id):
        rows = app.db.execute('SELECT id, username, title, url, time '
                              'FROM link WHERE id=?', [id])
        rows = list(rows)
        if not rows:
            return None
        row = rows[0]
        return cls(row[1], row[2], row[3], row[4], id=row[0])

    def insert(self):
        cursor = app.db.cursor()
        cursor.execute('INSERT INTO link (username, title, url, time) '
                       'VALUES (?, ?, ?, ?)', [
            self.username, self.title, self.url, self.time
        ])
        self.id = cursor.lastrowid


class Comment(object):

    def __init__(self, username, content, time=None, link_id=None, id=None):
        self.username = username
        self.content = content
        self.time = time or int(now())
        self.link_id = link_id
        self.id = id

    def insert(self):
        cursor = app.db.cursor()
        cursor.execute('INSERT INTO comment (username, content, time, '
                       'link_id) VALUES (?, ?, ?, ?)', [
            self.username, self.content, self.time, self.link_id
        ])
        self.id = cursor.lastrowid


class User(Principal):

    NORMAL = 0x00
    MODERATOR = 0x01
    ADMIN = 0x02

    def __init__(self, login, password, email, role=0, id=None):
        Principal.__init__(self, login)
        self.password = password
        self.email = email
        self.role = role
        self.id = id

    @classmethod
    def get(cls, login):
        rows = app.db.execute('SELECT id, password, email, role '
                              'FROM user WHERE login=?', [login])
        rows = list(rows)
        if not rows:
            return None
        row = rows[0]
        return cls(login, row[1], row[2], row[3], id=row[0])

    def insert(self):
        cursor = app.db.cursor()
        cursor.execute('INSERT INTO user (login, password, email, role) '
                       'VALUES (?, ?, ?, ?)', [
            self.name, self.password, self.email, self.role
        ])
        self.id = cursor.lastrowid

    def _get_is_admin(self):
        return self.role >= self.ADMIN
    def _set_is_admin(self, value):
        if value:
            self.role ^= self.ADMIN
        else:
            self.role |= self.ADMIN
    is_admin = property(_get_is_admin, _set_is_admin)

    def _get_is_moderator(self):
        return self.role >= self.MODERATOR
    def _set_is_moderator(self):
        if value:
            self.role ^= self.MODERATOR
        else:
            self.role |= self.MODERATOR
    is_moderator = property(_get_is_moderator, _set_is_moderator)
