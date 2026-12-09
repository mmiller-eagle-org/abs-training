"""Market Sector unit tests: the sync (scripts/sync_catalog.py) and the live catalog (assets/js/course-catalog.js)
read the content object attribute MarketSector (225723077) from whichever public source publishes it, and never the
user attribute Market_Sector (225569412). Sample shapes: (a) a CatalogOut column, (b) a portal search facet or result
field, (c) the course details page's content attributes. Run: python -m unittest discover -s tests -p "test_*.py"
"""
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import sync_catalog as s  # noqa: E402

CFG = s.MARKET_SECTOR


class FakePortal:
    def __init__(self, facets=None):
        self.facets = facets or []


class Settings(unittest.TestCase):
    def test_reads_the_content_object_attribute_and_ignores_the_user_one(self):
        self.assertEqual((CFG['name'], CFG['id']), ('MarketSector', '225723077'))
        self.assertEqual((CFG['ignore_name'], CFG['ignore_id']), ('Market_Sector', '225569412'))
        self.assertEqual([i['label'] for i in CFG['industries']], ['Marine', 'Offshore', 'Government'])

    def test_match_ranks(self):
        self.assertEqual(s.sector_match('attr_225723077', CFG), 3)
        for name in ('MarketSector', 'marketSector', 'market_sector', 'Market Sector'):
            self.assertEqual(s.sector_match(name, CFG), 2, name)
        self.assertEqual(s.sector_match('industry', CFG), 1)
        for name in ('Market_Sector', 'attr_225569412', 'courseTitle', ''):
            self.assertEqual(s.sector_match(name, CFG), 0, name)

    def test_values_and_mapping(self):
        self.assertEqual(s.sector_values('Marine, Offshore'), ['Marine', 'Offshore'])
        self.assertEqual(s.sector_values('Marine;Offshore | Government'), ['Marine', 'Offshore', 'Government'])
        self.assertEqual(s.sector_values(['Marine', {'name': 'Offshore'}, 'Marine']), ['Marine', 'Offshore'])
        self.assertEqual(s.map_sectors(['maritime', 'Oil & Gas', 'Naval', 'Inland Waterways'], CFG),
                         (['Marine', 'Offshore', 'Government'], ['Inland Waterways']))


class SourceA_CatalogOut(unittest.TestCase):
    ITEMS = [
        {'courseId': 1, 'courseTitle': 'A', 'marketSector': 'Marine, Offshore', 'Market_Sector': 'Government'},
        {'courseId': 2, 'courseTitle': 'B', 'marketSector': ['Government']},
        {'courseId': 3, 'courseTitle': 'C', 'marketSector': None},
    ]

    def test_column_by_name_wins_and_user_attribute_is_ignored(self):
        by_id, column, score = s.feed_sectors(self.ITEMS, CFG)
        self.assertEqual((column, score), ('marketSector', 2))
        self.assertEqual(by_id, {'1': ['Marine', 'Offshore'], '2': ['Government']})

    def test_column_by_id_wins_over_generic(self):
        items = [{'courseId': 1, 'industry': 'Marine', 'attr_225723077': 'Offshore'}]
        self.assertEqual(s.feed_sectors(items, CFG)[1:], ('attr_225723077', 3))

    def test_no_column(self):
        self.assertEqual(s.feed_sectors([{'courseId': 1, 'courseTitle': 'A'}], CFG), ({}, '', 0))

    def test_apply_tags_courses_and_reports(self):
        courses = [{'id': '1', 'title': 'A', 'market_sectors': []}, {'id': '2', 'title': 'B', 'market_sectors': []},
                   {'id': '3', 'title': 'C', 'market_sectors': []}]
        line = s.apply_market_sectors(FakePortal(), courses, CFG, catalog_items=self.ITEMS)
        self.assertEqual([c['market_sectors'] for c in courses], [['Marine', 'Offshore'], ['Government'], []])
        self.assertNotIn('market_sector_values', courses[2])
        self.assertIn('CatalogOut column "marketSector" (attribute name MarketSector)', line)
        self.assertIn('2 of 3 courses tagged', line)
        self.assertIn('unmapped values: none', line)

    def test_not_found_line(self):
        courses = [{'id': '1', 'title': 'A', 'market_sectors': []}]
        line = s.apply_market_sectors(FakePortal(), courses, CFG, catalog_items=[{'courseId': 1}])
        self.assertTrue(line.startswith('Market Sector: not found in any public source'), line)
        self.assertEqual(courses[0]['market_sectors'], [])


class SourceB_SearchFacetAndResults(unittest.TestCase):
    FACETS = [
        {'facetName': {'value': 'Category'}, 'trackingName': 'CATEGORY', 'values': [{'name': 'Safety', 'count': 9}]},
        {'facetName': {'value': 'Market Sector'}, 'trackingName': 'MARKETSECTOR',
         'values': [{'name': 'Marine', 'count': 40}, {'name': 'Offshore', 'count': 12}]},
    ]

    def test_facet_found(self):
        name, values, score = s.facet_sectors(self.FACETS, CFG)
        self.assertEqual((name, score), ('Market Sector', 2))
        self.assertEqual(values, [('Marine', 40), ('Offshore', 12)])

    def test_result_card_and_field(self):
        result = {'cid': 1, 'metadata3': [{'html': '<span class="MarketSector"><label>Market Sector</label>Marine, Offshore</span>'}]}
        self.assertEqual(s.result_sectors(result, CFG)[0], ['Marine', 'Offshore'])
        self.assertEqual(s.result_sectors({'cid': 1, 'marketSector': 'Government'}, CFG)[:2], (['Government'], 'field marketSector'))

    def test_apply_reports_facet_unmapped_values(self):
        courses = [{'id': '1', 'title': 'A', 'market_sectors': ['Inland Waterways', 'Marine'],
                    'market_sector_sources': ['portal search result attribute MarketSector (attribute name MarketSector)']}]
        line = s.apply_market_sectors(FakePortal(self.FACETS), courses, CFG, catalog_items=[])
        self.assertEqual(courses[0]['market_sectors'], ['Marine'])
        self.assertEqual(courses[0]['market_sector_values'], ['Inland Waterways', 'Marine'])
        self.assertIn('portal search facet "Market Sector"', line)
        self.assertIn('unmapped values: Inland Waterways', line)


class SourceC_ContentAttributes(unittest.TestCase):
    def test_attribute_next_to_sku(self):
        widget = ('<span class="SKU"><label>SKU</label>C-ASC001</span>'
                  '<span class="MarketSector"><label>Market Sector</label>Marine | Government</span>')
        values, what, score = s.attribute_sectors(widget, CFG)
        self.assertEqual(values, ['Marine', 'Government'])
        self.assertEqual(score, 3)

    def test_user_attribute_with_the_same_label_is_ignored(self):
        widget = '<span class="Market_Sector"><label>Market Sector</label>Offshore</span>'
        self.assertEqual(s.attribute_sectors(widget, CFG)[0], [])
        both = widget + '<span class="MarketSector"><label>Market Sector</label>Marine</span>'
        self.assertEqual(s.attribute_sectors(both, CFG)[0], ['Marine'])

    def test_label_only_and_text(self):
        self.assertEqual(s.attribute_sectors('<div><label>Market Sector</label><span>Offshore</span></div>', CFG)[0], ['Offshore'])
        self.assertEqual(s.attribute_sectors('<p>Market Sector: Marine, Offshore</p>', CFG)[0], ['Marine', 'Offshore'])

    def test_todays_widget_has_none(self):
        self.assertEqual(s.attribute_sectors('<span class="SKU"><label>SKU</label>C-ASC001</span>', CFG), ([], '', 0))

    def test_categories_group_still_read(self):
        widget = ('<p class="parent">Safety</p><p class="parent">Market Sector</p><p class="child-1">Marine</p>'
                  '<p class="parent">Search by Skill</p><p class="child-1">Auditing</p>')
        self.assertEqual(s.course_categories(widget), (['Safety'], ['Auditing'], ['Marine']))


@unittest.skipUnless(shutil.which('node'), 'Node.js not installed')
class LiveCatalogScript(unittest.TestCase):
    """assets/js/course-catalog.js applies the same rules to CatalogOut for courses the sync hasn't copied yet."""

    def test_same_rules_in_the_browser_script(self):
        settings = {'attribute': {'name': CFG['name'], 'id': CFG['id'], 'label': CFG['label']},
                    'ignore': {'name': CFG['ignore_name'], 'id': CFG['ignore_id']},
                    'industries': [{'id': i['id'], 'label': i['label'], 'names': i['names']} for i in CFG['industries']]}
        script = """
global.window = { absMarketSector: %s };
global.document = { getElementById: function () { return null; } };
require(%s);
var cat = window.absCatalog;
var items = [
  { courseId: 1, courseTitle: 'New Course', marketSector: 'Maritime; Oil & Gas', Market_Sector: 'Government' },
  { courseId: 2, courseTitle: 'Untagged Course' }
];
var merged = cat.merge(items);
console.log(JSON.stringify({
  key: cat.sectorKey(items),
  ranks: ['attr_225723077', 'MarketSector', 'market_sector', 'industry', 'Market_Sector', 'attr_225569412'].map(cat.sectorMatch),
  values: cat.sectorValues(['Marine', { name: 'Offshore' }, 'Marine']),
  industries: merged.map(function (c) { return [c.id, c.industries]; })
}));
""" % (json.dumps(settings), json.dumps(os.path.join(ROOT, 'assets', 'js', 'course-catalog.js')))
        out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout
        got = json.loads(out)
        self.assertEqual(got['key'], 'marketSector')
        self.assertEqual(got['ranks'], [3, 2, 2, 1, 0, 0])
        self.assertEqual(got['values'], ['Marine', 'Offshore'])
        self.assertEqual(dict(got['industries']), {'1': ['marine', 'offshore'], '2': []})


if __name__ == '__main__':
    unittest.main()
