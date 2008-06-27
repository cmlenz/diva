# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

from pygments.lexers.agile import PythonLexer
from pygments.lexer import RegexLexer, bygroups, using
from pygments.token import Comment, Keyword, Literal, Name, Operator, \
                           Punctuation, String, Text, Whitespace


class RoutingConfLexer(RegexLexer):
    """Pygments lexer for Diva routing configuration files."""

    name = 'Diva routing configuration'
    aliases = ['routingconf']
    filenames = ['routing.cfg', 'routing.conf']
    mimetypes = ['text/x-diva-routing']

    tokens = {
        'root': [
            (r'\s+(\n)', Whitespace),
            (r'#.*?$', Comment),
            (r'^(?:(\w+)(:)(\s+))?(/)',
             bygroups(Keyword, Punctuation, Whitespace, String), 'path'),
        ],
        'path': [
            (r'[^\s{]', String),
            (r'({)(\w+)(})', bygroups(Punctuation, Name.Variable, Punctuation)),
            (r'({)(\w+)(:)([^}]+)(})',
             bygroups(Punctuation, Name.Variable, Operator, String.Regex,
                      Punctuation)),
            (r'\s+', Whitespace, 'target')
        ],
        'target': [
            (r'(?:(\s*)(->)(\s*)([\w.]+)([:.])([\w]+))?(\n)',
             bygroups(Whitespace, Operator, Whitespace, Name.Namespace,
                      Punctuation, Name.Attribute, Whitespace), 'defaults')
        ],
        'defaults': [
            (r'(\s+)(\w+)(\s*)([=])(\s*)(.*)(\n)',
             bygroups(Whitespace, Name.Attribute, Whitespace, Operator,
                      Whitespace, using(PythonLexer), Whitespace)),
            (r'', Text, '#pop:3')
        ]
    }
