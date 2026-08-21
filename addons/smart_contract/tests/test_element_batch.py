# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestElementBatchCreate(TransactionCase):
    """Regression tests for batch creation of ``smart.contract.element``.

    ``smart.contract.element.create`` is ``@api.model_create_multi``: a single
    call may create several elements belonging to *different* contracts (this
    is what Odoo does when a contract is saved together with several annexes,
    each carrying its own ``elemente_ids``). Resolving ``contract_id`` and
    renumbering must therefore stay batch-safe - a naive ``res.contract_rel_id``
    used to raise ``ValueError: Expected singleton: smart.contract(15, 16, 17)``.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Contract = cls.env['smart.contract']
        cls.Element = cls.env['smart.contract.element']

    def test_batch_create_root_elements_across_contracts(self):
        # One create() call producing one root article for each of three
        # distinct contracts - the exact shape that triggered the RPC error.
        c1, c2, c3 = self.Contract.create([{}, {}, {}])
        elements = self.Element.create([
            {'name': 'E1', 'tip': 'articol', 'contract_rel_id': c1.id},
            {'name': 'E2', 'tip': 'articol', 'contract_rel_id': c2.id},
            {'name': 'E3', 'tip': 'articol', 'contract_rel_id': c3.id},
        ])
        self.assertEqual(len(elements), 3)
        # Each element's contract_id is resolved from its own contract_rel_id.
        self.assertEqual(elements[0].contract_id, c1)
        self.assertEqual(elements[1].contract_id, c2)
        self.assertEqual(elements[2].contract_id, c3)
        # Numbering is per contract: every contract's single article is #1.
        for contract in (c1, c2, c3):
            self.assertEqual(len(contract.elemente_ids), 1)
            self.assertEqual(contract.elemente_ids.order, 1)
            self.assertTrue(contract.elemente_ids.numar,
                            "reNumber ran for this contract")

    def test_batch_create_root_elements_same_contract_are_numbered(self):
        # Several root articles created in one batch for the same contract must
        # each receive a distinct order/number after renumbering.
        contract = self.Contract.create({})
        self.Element.create([
            {'name': 'A', 'tip': 'articol', 'contract_rel_id': contract.id},
            {'name': 'B', 'tip': 'articol', 'contract_rel_id': contract.id},
            {'name': 'C', 'tip': 'articol', 'contract_rel_id': contract.id},
        ])
        self.assertEqual(
            sorted(contract.elemente_ids.mapped('order')), [1, 2, 3],
            "each article in the same contract gets a distinct order")

    def test_batch_create_children_resolve_parent_contract(self):
        # A batch mixing elements attached through ``parent_id`` (child of an
        # existing element) must resolve ``contract_id`` from that parent.
        contract = self.Contract.create({})
        chapter = self.Element.create({
            'name': 'Chapter', 'tip': 'capitol', 'contract_rel_id': contract.id,
        })
        children = self.Element.create([
            {'name': 'child-1', 'tip': 'articol', 'parent_id': chapter.id},
            {'name': 'child-2', 'tip': 'articol', 'parent_id': chapter.id},
        ])
        self.assertEqual(children.mapped('contract_id'), contract)
