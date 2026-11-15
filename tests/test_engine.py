import math
import pytest
from engine.pipeline import analyze


def row(text, id='r1', product='p1', date='2026-10-01', customer='c1', **extra):
    return {'id':id,'text':text,'product_id':product,'created_at':date,'customer_id':customer,'source':'review', **extra}


def test_empty_input_is_explicit():
    result = analyze([])
    assert result['issues'] == []
    assert result['summary']['unique_records'] == 0
    assert result['summary']['date_range']['end'] is None


def test_bad_records_rejected_without_crash():
    result = analyze([{}, {'text':''}, {'text':None}, 'text', row('Battery drains rapidly.')])
    assert result['summary']['rejected_records'] == 4
    assert result['summary']['unique_records'] == 1


def test_dedup_preserves_inputs_but_not_counts():
    result = analyze([row('Battery drains rapidly.'), row('BATTERY drains rapidly!',id='r2',customer='c2')])
    assert result['summary']['duplicates_removed'] == 1
    assert result['issues'][0]['complaint_count'] == 1
    assert result['records'][1]['analysis']['duplicate_of'] == 'r1'


def test_same_text_distinct_products_not_deduped():
    result = analyze([row('Battery drains rapidly.'), row('Battery drains rapidly.',id='r2',product='p2')])
    assert result['summary']['unique_records'] == 2
    assert len(result['issues']) == 2


def test_repeated_id_does_not_double_count():
    result = analyze([row('Battery drains rapidly.'), row('Screen is broken.')])
    assert result['summary']['duplicates_removed'] == 1


def test_mixed_aspect_sentiment_stays_local():
    result = analyze([row('Battery drains rapidly but the screen is excellent.')])
    assert [i['aspect'] for i in result['issues']] == ['battery']
    aspects = {a['aspect']:a['sentiment'] for a in result['records'][0]['analysis']['aspects']}
    assert aspects == {'battery':'negative','display':'positive'}


@pytest.mark.parametrize('text', ['No battery problems.', 'The battery is not bad.', 'No battery swelling.', 'There is no smoke from the charger.', 'The screen works well.'])
def test_negated_complaints_and_positive_feedback_not_issues(text):
    assert analyze([row(text)])['issues'] == []


def test_negated_positive_is_complaint():
    issue = analyze([row('The keyboard is not good.')])['issues'][0]
    assert issue['aspect'] == 'keyboard'
    assert issue['complaint_count'] == 1


def test_rare_safety_signal_overrides_popularity():
    rows = [row(f'The casing has scratch number {i}.',id=f'a{i}',customer=f'c{i}') for i in range(40)]
    rows += [row('The charger emitted smoke.',id='danger')]
    result = analyze(rows)
    top = result['issues'][0]
    assert top['aspect'] == 'charging'
    assert top['priority_score'] >= 95
    assert top['tier'] == 'critical'
    assert top['requires_human_review'] is True
    assert top['baseline_ranks']['frequency'] == 2


def test_score_exactly_decomposes():
    issue = analyze([row('The battery is swollen.')])['issues'][0]
    expected = sum(f['contribution'] for f in issue['factors'].values()) + issue['safety_adjustment']
    assert math.isclose(issue['priority_score'], expected, abs_tol=1e-6)
    assert math.isclose(sum(f['weight'] for f in issue['factors'].values()), 1.0)


def test_custom_weights_normalized_and_transparent():
    issue = analyze([row('The screen is broken.')], {'weights':{'severity':3}})['issues'][0]
    assert math.isclose(issue['factors']['severity']['weight'], 3 / 3.7)


@pytest.mark.parametrize('config', [{'weights':{'severity':-1}}, {'weights':{'invented':1}}, {'weights':{'severity':float('nan')}}, {'trend_window_days':0}])
def test_invalid_config_rejected(config):
    with pytest.raises(ValueError):
        analyze([], config)


def test_missing_dates_are_not_fabricated():
    issue = analyze([row('The battery drains rapidly.',date='not-a-date')])['issues'][0]
    assert issue['trend']['anchor_date'] is None
    assert issue['factors']['trend']['value'] == 0
    assert issue['evidence'][0]['created_at'] is None


def test_trend_uses_data_end_not_system_clock():
    rows = [row('The battery is excellent.',id='early',date='2024-01-01'),
            row('The battery drains after 20 minutes.',id='old',date='2024-01-15'),
            row('The battery drains after 30 minutes.',id='new1',date='2024-02-01'),
            row('The battery drains after 40 minutes.',id='new2',date='2024-02-02')]
    issue = analyze(rows)['issues'][0]
    assert issue['trend']['anchor_date'].startswith('2024-02-02')
    assert issue['trend']['recent_count'] == 2
    assert issue['trend']['previous_count'] == 1
    assert issue['trend']['observation_span_sufficient'] is True
    assert math.isclose(issue['factors']['trend']['value'], 1/3)


def test_short_history_no_growth_claim():
    issue = analyze([row('Battery is broken.')])['issues'][0]
    assert issue['trend']['observation_span_sufficient'] is False
    assert issue['factors']['trend']['value'] == 0


def test_same_record_repeated_aspect_counts_once():
    issue = analyze([row('Battery drains rapidly. The battery is broken.')])['issues'][0]
    assert issue['complaint_count'] == 1


def test_no_unsupported_revenue_or_attachment_inference():
    issue = analyze([row('The battery drains rapidly.',attachments=[{'name':'photo.jpg'}],rating=1,units_sold=1000)])['issues'][0]
    assert issue['revenue_at_risk'] is None
    assert issue['evidence'][0]['attachment_count'] == 1
    assert issue['evidence_completeness'] == 1
    assert issue['complaint_rate'] == 1


def test_nonnegative_safety_denial_does_not_override():
    result = analyze([row('No smoke from the charger but the battery drains rapidly.')])
    assert not any(i['safety_override'] for i in result['issues'])


def test_determinism_and_stable_ids():
    rows = [row('Battery is broken.'), row('The screen is dim.',id='r2')]
    assert analyze(rows) == analyze(rows)
    assert {i['id'] for i in analyze(rows)['issues']} == {'p1:battery','p1:display'}


@pytest.mark.parametrize('text', ['Battery is not charging.', 'The battery does not hold a charge.', 'The charger stopped working.'])
def test_explicit_power_failure_phrases(text):
    result = analyze([row(text)])
    assert result['summary']['complaint_records'] == 1


def test_melted_adapter_is_safety_signal():
    issue = analyze([row('The charger casing melted.')])['issues'][0]
    assert issue['safety_override'] is True


def test_product_with_short_history_cannot_borrow_other_product_coverage():
    rows = [row('The battery is excellent.',id='old',product='p2',date='2026-08-01'),
            row('The battery drains rapidly.',id='new',product='p1',date='2026-10-01')]
    issue = analyze(rows)['issues'][0]
    assert issue['trend']['observation_span_sufficient'] is False
    assert issue['factors']['trend']['value'] == 0


def test_ml_model_is_used_without_gold_aspect_inputs():
    result=analyze([row('The screen is a joy to use.')])
    aspect=result['records'][0]['analysis']['aspects'][0]
    assert aspect['sentiment']=='positive'
    assert aspect['sentiment_methods']==['tfidf_logistic_regression']
    assert result['summary']['model_inference_aspects']==1
    assert result['config']['model_metadata']['training_examples']==2312
    assert len(result['config']['model_metadata']['sha256'])==64
    assert result['schema_version']=='signaldesk.analysis.v2'


def test_learned_negative_without_a_literal_complaint_keyword():
    result=analyze([row('The software interface makes everything a chore.')])
    evidence=result['issues'][0]['evidence'][0]
    assert evidence['sentiment_methods']==['tfidf_logistic_regression']
    assert evidence['sentiment']=='negative'
    assert evidence['model_prediction']=='negative'
    assert abs(sum(evidence['uncalibrated_class_probabilities'].values())-1)<1e-9


@pytest.mark.parametrize('text',['The battery burns through power quickly.','The battery is burning through power quickly.','The Fire TV works well.','This Kindle Fire tablet has a good display.','The smoke detector works well.'])
def test_hazard_metaphors_and_product_names_are_not_safety_events(text):
    result=analyze([row(text)])
    assert not any(i['safety_override'] for i in result['issues'])


def test_no_screen_problems_guard_corrects_raw_model_prediction():
    result=analyze([row('The screen has no problems.')])
    assert result['issues']==[]
    aspect=result['records'][0]['analysis']['aspects'][0]
    assert aspect['sentiment_methods']==['explicit_negation_guard']
    assert aspect['sentiment']=='positive'


def test_multiple_aspects_with_shared_negative_predicate():
    result=analyze([row('The screen and keyboard are terrible.')])
    assert {i['aspect'] for i in result['issues']}=={'display','keyboard'}


def test_mixed_predicates_split_before_model_inference():
    result=analyze([row('The battery is great and the screen is broken.')])
    assert {i['aspect'] for i in result['issues']}=={'display'}
    assert next(a for a in result['records'][0]['analysis']['aspects'] if a['aspect']=='battery')['sentiment']=='positive'


def test_general_review_fallback_retains_uncategorized_complaint():
    result=analyze([row('Complete waste of money.')])
    assert result['summary']['general_fallback_records']==1
    assert result['issues'][0]['aspect']=='general_experience'
    assert result['issues'][0]['evidence'][0]['aspect_detection_methods']==['general_review_fallback']


def test_streamed_batched_input_keeps_exact_counts_without_records_copy():
    callback=[]
    records=(row(f'The battery drains after {i+10} minutes.',id=f'r{i}',customer=f'c{i}') for i in range(11))
    result=analyze(records,{'include_records':False,'batch_size':4},progress_callback=callback.append)
    assert result['records']==[]
    assert result['summary']['unique_records']==11
    assert result['issues'][0]['complaint_count']==11
    assert result['issues'][0]['evidence_count']==11
    assert callback[-1]=={'stage':'complete','processed':11,'total':None}
    assert [x['processed'] for x in callback]==sorted(x['processed'] for x in callback)
    assert len([x for x in callback if x['stage']=='inference'])==3


def test_evidence_cap_does_not_change_aggregate_priority():
    records=[row(f'The battery drains after {i+10} minutes.',id=f'r{i}',customer=f'c{i}') for i in range(10)]
    full=analyze(records)['issues'][0]
    sampled=analyze(records,{'evidence_limit':2,'include_records':False})['issues'][0]
    assert sampled['complaint_count']==full['complaint_count']==10
    assert sampled['priority_score']==full['priority_score']
    assert sampled['evidence_count']==10 and len(sampled['evidence'])==2
    assert sampled['evidence_sampled'] is True


def test_safety_preserved_in_bounded_evidence_sample():
    records=[row(f'The charger is bad at socket {i}.',id=f'r{i}') for i in range(6)]
    records.append(row('The charger emitted smoke.',id='hazard'))
    result=analyze(records,{'evidence_limit':1})
    issue=next(i for i in result['issues'] if i['aspect']=='charging')
    assert issue['evidence'][0]['record_id']=='hazard'
    assert issue['priority_score']>=95


def test_model_loaded_once_for_multiple_chunks(monkeypatch):
    import engine.sentiment_model as model_module
    model_module._load_cached.cache_clear()
    model_module._load_review_cached.cache_clear()
    import joblib
    real_load=joblib.load;calls=[]
    def tracked_load(path):
        calls.append(path);return real_load(path)
    monkeypatch.setattr(joblib,'load',tracked_load)
    records=[row(f'The battery drains after {i+10} minutes.',id=f'r{i}') for i in range(9)]
    analyze(records,{'batch_size':2})
    assert len(calls)==2
    assert len(set(calls))==2


def test_identifier_suffix_does_not_create_second_issue_or_generic_durability():
    result=analyze([row('The charger stopped working. Case reference SD-0001.')])
    assert {i['aspect'] for i in result['issues']}=={'charging'}
    assert result['summary']['general_fallback_records']==0


@pytest.mark.parametrize('text',[
    'When I shot images of a burning fire in my fireplace the lens showed glare spots.',
    'A spark flew right into the lens.',
    'The headphone speakers are bulgy and this is a five star review.',
    'After burning these puppies in for 24 hours the sound quality impresses.',
    'The headphones sound good after burning them in 24/7.',
    'The tweeters are adjustable to fire in the direction you want.',
    'I love my Koss Spark Plugs headphones.',
    'The songs were burned into CDs and sound excellent.',
    'With this camera you frame the shot and fire.',
    'The screen offers an explosion of color, detail and beauty.',
    'The GPS worked well in Angel Fire New Mexico.',
    'The keyboard center divide and bulge let my hands type without strain.',
    'The power adapter burned out after a year.',
    'This DVD burning software works well.',
])
def test_real_electronics_corpus_metaphors_are_not_safety_incidents(text):
    result=analyze([row(text)])
    assert not any(i['safety_override'] for i in result['issues'])


@pytest.mark.parametrize('text',[
    'The battery caught on fire.', 'My charger emitted smoke.',
    'Smoke came from the power adapter.', 'The charger started sparking.',
    'The battery exploded.', 'The battery is swollen.',
    'The charger casing melted.', 'The wire insulation melted.',
    'It burned my skin.', 'I got an electric shock from the charger.',
])
def test_explicit_product_hazard_phrases_trigger_human_review(text):
    result=analyze([row(text)])
    assert any(i['safety_override'] for i in result['issues'])
    assert result['issues'][0]['priority_score']>=95


@pytest.mark.parametrize('text', [
    "I'd rather see smoke coming from this unit than from my expensive TV.",
    "At least I don't have to worry it catching fire when I leave. It never gets hot.",
    "You don't ever have to worry about a rechargeable battery swelling or leaking.",
    "If the battery caught fire I would return it.",
    "I can touch the charger without burning my hand.",
])
def test_hypothetical_and_denied_incidents_are_not_escalated(text):
    assert not any(i['safety_override'] for i in analyze([row(text)])['issues'])


def test_general_fallback_uses_electronics_model_with_weak_label_provenance():
    result=analyze([row('I would recommend this to anyone. It is exactly what I needed.')])
    aspect=result['records'][0]['analysis']['aspects'][0]
    assert aspect['aspect']=='general_experience'
    assert aspect['sentiment_methods']==['electronics_review_tfidf']
    assert aspect['sentiment']=='positive'
    assert result['summary']['review_model_inferences']==1
    assert result['summary']['aspect_model_inferences']==0
    meta=result['config']['review_model_metadata']
    assert meta['training_examples']==78049
    assert 'weak' in meta['label_mapping']


def test_extractable_aspect_keeps_separate_semeval_model():
    result=analyze([row('The screen is a joy to use.')])
    assert result['summary']['review_model_inferences']==0
    assert result['summary']['aspect_model_inferences']==1
    assert result['records'][0]['analysis']['aspects'][0]['sentiment_methods']==['tfidf_logistic_regression']


def test_comma_separates_distinct_aspect_predicates():
    result=analyze([row('The battery is excellent, the screen is broken.')])
    assert {i['aspect'] for i in result['issues']}=={'display'}
    aspects={a['aspect']:a['sentiment'] for a in result['records'][0]['analysis']['aspects']}
    assert aspects['battery']=='positive'


def test_comma_subject_list_preserves_shared_negative_predicate():
    result=analyze([row('The screen, keyboard and trackpad are terrible.')])
    assert {i['aspect'] for i in result['issues']}=={'display','keyboard'}


def test_unplugging_speaker_does_not_invent_battery_issue():
    result=analyze([row('I unplugged the speaker because the audio was distorted.')])
    assert 'battery' not in {a['aspect'] for a in result['records'][0]['analysis']['aspects']}


def test_battery_incident_does_not_assign_safety_to_camera_mention():
    result=analyze([row('The camera took a few pictures before the battery swelled.')])
    aspects={a['aspect']:a for a in result['records'][0]['analysis']['aspects']}
    assert aspects['battery']['safety'] is True
    assert aspects['camera']['safety'] is False
