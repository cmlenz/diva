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

from random import choice

from paste.script import templates

__all__ = []
__docformat__ = 'restructuredtext en'

SECRET_CHARS = 'abcdefghijklmnopqrstuvwxyz0123456789!@#$%^&*(-_=+)'


class WebappTemplate(templates.Template):
    """Paster script template for webapp projects."""

    vars = [
        templates.var(
            'secret', 'secret key for cookie encryption',
            default = ''.join([choice(SECRET_CHARS) for i in range(48)])
        ),
    ]

    egg_plugins = ['Webapp']
    required_templates = []
    summary = 'Template for webapp projects'
    _template_dir = 'templates'
