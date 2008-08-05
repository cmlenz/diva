# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

def compare_filters(filter1, filter2):
    for feature in filter2.requires:
        if feature in filter1.provides:
            return -1
    for feature in filter1.requires:
        if feature in filter2.provides:
            return 1
    return cmp(len(filter1.requires), len(filter2.requires))

def register(requires=(), provides=()):
    if not isinstance(requires, (list, tuple)):
        requires = (requires,)
    if not isinstance(provides, (list, tuple)):
        provides = (provides,)

    def decorate(func):
        func.requires = tuple(requires)
        func.provides = tuple(provides)
        return func

    return decorate
