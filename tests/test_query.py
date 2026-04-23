"""tests/test_query.py — Query 构造和属性测试。"""
from dataclasses import dataclass
from star_world import Component, SingletonComponent, Query
from star_world.core.types import AccessMode


@dataclass
class A(Component): pass
@dataclass
class B(Component): pass
@dataclass
class C(Component): pass
@dataclass
class S(SingletonComponent): pass


class TestQuery:
    def test_ro_components(self):
        q = Query().ro(A, B)
        assert q.ro_components() == {A, B}
        assert q.rw_components() == set()

    def test_rw_components(self):
        q = Query().rw(A).ro(B)
        assert q.rw_components() == {A}
        assert q.ro_components() == {B}

    def test_excludes(self):
        q = Query().ro(A).exclude(C)
        assert C in q.excludes

    def test_required_components(self):
        q = Query().ro(A, B).rw(C)
        assert q.required_components() == {A, B, C}

    def test_singleton_entries(self):
        q = Query().ro_singleton(S).ro(A)
        singletons = q.singleton_entries()
        assert len(singletons) == 1
        assert singletons[0].comp_type is S
        assert singletons[0].is_singleton

    def test_chaining(self):
        q = Query().ro(A).rw(B).exclude(C).ro_singleton(S)
        assert len(q.entries) == 3  # A(ro), B(rw), S(ro_singleton)
        assert q.excludes == {C}
