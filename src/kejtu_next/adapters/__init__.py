"""Concrete IO, wired only by bootstrap.

Folders here are adapter families, one outside concern each: ``models``,
``storage``, ``mcp`` (tool connections), ``web``, ``skills``. A family imports
``core``, ``ports`` and itself, never another family.

Single files here are shared adapter modules: one responsibility that several
families need, named after it. A family may import them; they import only
``core`` and ``ports``, no family and no other shared module. Each is declared,
with the reason for the rule, in ``tests/test_boundaries.py``
(``SHARED_ADAPTER_MODULES``), which fails for a new file here until it is added.
A helper only one family uses belongs inside that family, not here.
"""
