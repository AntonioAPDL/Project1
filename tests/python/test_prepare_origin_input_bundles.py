"""Offline scientific and publication-safety checks for data-only bundles."""
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

import numpy as np
import pandas as pd

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
SPEC=importlib.util.spec_from_file_location('prepare_origin_input_bundles',REPO/'scripts/prepare_origin_input_bundles.py')
bundle=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bundle)
ORIGIN='2021-01-23'


def synthetic_forecasts():
    native=[]
    for member in range(31):
        for lead in range(0,697,6):
            for variable in (['SOILW'] if lead==0 else ['SOILW','APCP']):
                native.append({'origin':ORIGIN,'cycle_hour_utc':0,'member':member,'lead_hours':lead,
                    'short_name':variable,'value':0.2+member/1000+lead/100000 if variable=='SOILW' else 1+member/100+lead/1000,
                    'units':'Proportion' if variable=='SOILW' else 'kg m**-2',
                    'start_step_hours':lead if variable=='SOILW' else lead-6,'end_step_hours':lead,
                    'step_type':'instant' if variable=='SOILW' else 'accum',
                    'selected_cell_lat':37.0,'selected_cell_lon_0_360':238.0})
    daily=[]
    for target in pd.date_range('2021-01-24',periods=28):
        day=(target.date()-pd.Timestamp(ORIGIN).date()).days
        ends=[24*day+step for step in [6,12,18,24]]
        for member in range(31):
            daily.append({'origin':ORIGIN,'target_date':target.strftime('%Y-%m-%d'),'forecast_day':day,'member':member,
                'precip_mm':sum(1+member/100+lead/1000 for lead in ends),
                'soil_m3_m3':sum(0.2+member/1000+lead/100000 for lead in ends)/4,
                'interval_start_utc':target.strftime('%Y-%m-%dT00:00:00Z'),
                'interval_end_utc':(target+pd.Timedelta(days=1)).strftime('%Y-%m-%dT00:00:00Z'),
                'native_precip_intervals':4,'native_soil_samples':4,
                'soil_daily_statistic':'six_hour_right_endpoint_mean','time_contract':bundle.GEFS_TIME_CONTRACT})
    return pd.DataFrame(native),pd.DataFrame(daily)


def member_matrix(members,horizon):
    first=0 if members==51 else 1
    return pd.DataFrame({'target_date':bundle.expected_dates(ORIGIN,horizon),
                         **{f'member_{m:02d}':[float(m+1)]*horizon for m in range(first,first+members)}})


class NativeAndDailyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native,cls.daily=synthetic_forecasts()

    def test_independent_all_member_days_agree(self):
        result=bundle.independently_check_native_daily(self.native,self.daily,ORIGIN)
        self.assertEqual(result['checked_member_days'],31*28)
        self.assertLess(result['maximum_absolute_difference'],1e-12)

    def test_native_nan_cannot_silently_produce_zero_error(self):
        for variable in ['APCP','SOILW']:
            native=self.native.copy()
            native.loc[(native.short_name==variable)&(native.lead_hours==30)&(native.member==0),'value']=np.nan
            with self.subTest(variable=variable),self.assertRaisesRegex(ValueError,'nonfinite physical'):
                bundle.independently_check_native_daily(native,self.daily,ORIGIN)

    def test_rate_cannot_be_mistaken_for_precipitation_accumulation(self):
        native=self.native.copy()
        native.loc[native.short_name=='APCP','units']='kg m-2 s-1'
        with self.assertRaisesRegex(ValueError,'precipitation units'):
            bundle.independently_check_native_daily(native,self.daily,ORIGIN)

    def test_incomplete_native_member_coverage_is_refused(self):
        with self.assertRaisesRegex(ValueError,'coverage differs'):
            bundle.independently_check_native_daily(self.native.loc[self.native.member!=30],self.daily,ORIGIN)

    def test_native_wrong_cycle_is_refused(self):
        native=self.native.copy();native.loc[0,'cycle_hour_utc']=6
        with self.assertRaisesRegex(ValueError,'issue date or cycle'):
            bundle.independently_check_native_daily(native,self.daily,ORIGIN)

    def test_overlapping_precipitation_is_refused(self):
        native=self.native.copy()
        native.loc[(native.short_name=='APCP')&(native.lead_hours==30),'start_step_hours']=0
        with self.assertRaisesRegex(ValueError,'accumulation intervals'):
            bundle.independently_check_native_daily(native,self.daily,ORIGIN)

    def test_old_soil_sampling_contract_is_refused(self):
        daily=self.daily.copy();daily['native_soil_samples']=8
        with self.assertRaisesRegex(ValueError,'sampling or forecast-day'):
            bundle.validate_covariate_members(daily,ORIGIN)

    def test_old_time_contract_is_refused(self):
        daily=self.daily.copy();daily['time_contract']='gefs_point_daily_v1_calendar_start_utc'
        with self.assertRaisesRegex(ValueError,'sampling or forecast-day'):
            bundle.validate_covariate_members(daily,ORIGIN)

    def test_wrong_forecast_day_is_refused(self):
        daily=self.daily.copy();daily.loc[0,'forecast_day']=0
        with self.assertRaisesRegex(ValueError,'sampling or forecast-day'):
            bundle.validate_covariate_members(daily,ORIGIN)

    def test_daily_missing_member_is_refused(self):
        with self.assertRaisesRegex(ValueError,'Invalid or duplicate'):
            bundle.validate_covariate_members(self.daily.iloc[1:],ORIGIN)


class DischargeAndChronologyTests(unittest.TestCase):
    def test_exact_discharge_member_sets_are_accepted(self):
        for members,horizon in [(51,28),(7,8)]:
            self.assertEqual(bundle.validate_member_matrix(member_matrix(members,horizon),ORIGIN,horizon,members)['members'],members)

    def test_same_count_with_wrong_member_identity_is_refused(self):
        for members,horizon,last in [(51,28,'member_50'),(7,8,'member_07')]:
            frame=member_matrix(members,horizon).rename(columns={last:'member_99'})
            with self.subTest(members=members),self.assertRaisesRegex(ValueError,'dimensions differ'):
                bundle.validate_member_matrix(frame,ORIGIN,horizon,members)

    def test_documented_version_change_boundaries(self):
        cases={'2021-04-19':('2.0','2.2'),'2021-04-20':('2.1','2.2'),
               '2021-05-25':('2.1','2.2'),'2021-05-26':('2.1','3.1'),
               '2021-10-26':('2.1','3.1'),'2021-10-27':('2.1','3.2'),
               '2022-10-18':('2.1','3.2'),'2022-10-19':('2.1','3.3'),
               '2022-12-13':('2.1','3.3'),'2022-12-14':('2.1','3.4')}
        for origin,(nwm,glofas) in cases.items():
            self.assertEqual(bundle.expected_operational_versions(origin),{'nwm':nwm,'glofas':glofas})


class BundleFixture:
    def __init__(self,root):
        self.root=Path(root);self.output=self.root/'bundles';self.output.mkdir()
        self.config_path=self.root/'configuration.json'
        self.config_path.write_bytes((REPO/'config/origin_input_bundles_20261206.json').read_bytes())
        self.config=bundle.load_configuration(self.config_path)
        self.item=self.config['origins'][0]
        self.native,self.daily=synthetic_forecasts()
        self.gefs=self.root/'gefs';folder=self.gefs/f'origin={ORIGIN}';folder.mkdir(parents=True)
        self.native.to_csv(folder/'native_points.csv',index=False)
        self.daily.to_csv(folder/'daily_members.csv',index=False)
        self.gefs_manifest=folder/'manifest.json'
        bundle.atomic_json(self.gefs_manifest,{'origin':ORIGIN,'status':'complete','members':31,'horizon_days':28,
            'time_contract':bundle.GEFS_TIME_CONTRACT,'native_rows':31*233,'daily_rows':31*28,
            'files':{name:bundle.sha256(folder/name) for name in ['native_points.csv','daily_members.csv']}})
        self.nwm=self.root/'nwm';nwm_folder=self.nwm/f'origin={ORIGIN}';nwm_folder.mkdir(parents=True)
        member_matrix(7,8).to_csv(nwm_folder/'nws_members.csv',index=False)
        bundle.atomic_json(self.nwm/'manifest.json',{'all_matrices_qualified':True,'model_fitting_executed':False,
            'contract':{'time_policy':'source_utc','aggregation_scale':'raw_cms','storage_scale':'raw_cms',
                        'common_horizon_days':8,'units':'m^3/s','partial_last_day_allowed_only_for_reference_replay':False},
            'origins':{ORIGIN:{'origin':ORIGIN,'days':8,'members':list(range(1,8)),
                'source_issue_hours_utc':[12],'effective_issue_hours_utc':[12],
                'all_daily_bins_complete':True,'finite_nonnegative':True,'complete_eight_day_seven_member_matrix':True,
                'output_sha256':{'nws_members.csv':bundle.sha256(nwm_folder/'nws_members.csv')}}}})
        self.glofas=self.root/'glofas';glofas_folder=self.glofas/f'issue_date={ORIGIN}';glofas_folder.mkdir(parents=True)
        member_matrix(51,28).to_csv(glofas_folder/'glofas_members.csv',index=False)
        dates=pd.date_range('2010-01-01',ORIGIN).strftime('%Y-%m-%d').tolist()
        self.history=pd.DataFrame({'date':dates,'usgs_cms':1.0,'glofas_cms':1.2,'nws_cms':1.1,'ppt_mm':0.5,'soil_m3_m3':0.3,
                                   'usgs_source_id':'gauge','glofas_source_id':'glofas','nwm_source_id':'nwm'})
        verification=self.root/'verification.csv'
        pd.DataFrame({'date':bundle.expected_dates(ORIGIN,28),'value':np.arange(28)/10}).to_csv(verification,index=False)
        lineage=self.root/'nwm_history.csv';pd.DataFrame({'date':dates,'value':1.1,'source_id':'retrospective'}).to_csv(lineage,index=False)
        components={'nwm':{'path':str(lineage),'sha256':bundle.sha256(lineage)},
                    'gauge_verification':{'path':str(verification),'sha256':bundle.sha256(verification)}}
        for name,value in [('gauge',1.0),('glofas',1.2),('ppt',0.5),('soil',0.3)]:
            path=self.root/f'history_{name}.csv'
            pd.DataFrame({'date':dates,'value':value,'source_id':name}).to_csv(path,index=False)
            components[name]={'path':str(path),'sha256':bundle.sha256(path)}
        self.history_manifest=self.root/'history_manifest.json'
        bundle.atomic_json(self.history_manifest,{'selected_history_policy':bundle.PRIMARY_POLICY,
            'model_fitting_authorized':False,'original_inputs_modified':False,'primary_v20_daily_mean_qualified':True,
            'origins':{ORIGIN:{'glofas_component':'glofas','policies':{bundle.PRIMARY_POLICY:{'complete_since_requested_start':True,'nwm_component':'nwm'}}}},
            'components':components})

    def create(self):
        with patch.object(bundle,'GLOFAS',self.glofas),patch.object(bundle,'read_origin_history',return_value=self.history):
            return bundle.create_bundle(self.config_path,self.config,self.item,self.history_manifest,self.nwm,self.gefs,self.output)

    def rehash_member(self,name):
        folder=self.output/f'origin={ORIGIN}'
        manifest=bundle.read_json(folder/'bundle_manifest.json')
        path=folder/name;manifest['files'][name]={'sha256':bundle.sha256(path),'bytes':path.stat().st_size}
        bundle.atomic_json(folder/'bundle_manifest.json',manifest)


class CompleteBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.fixture=BundleFixture(self.temp.name)

    def tearDown(self):self.temp.cleanup()

    def test_complete_data_bundle_and_native_checks(self):
        self.fixture.create();folder=self.fixture.output/f'origin={ORIGIN}'
        result=bundle.verify_bundle(folder)
        self.assertEqual(result['independently_checked_native_member_days'],868)
        self.assertTrue(result['external_source_identities_verified'])
        self.assertFalse(result['model_fitting_authorized'])
        manifest=bundle.read_json(folder/'bundle_manifest.json')
        self.assertFalse(manifest['operational_version_labels']['native_file_version_certified'])
        self.assertEqual(manifest['operational_version_labels']['expected_by_documented_chronology'],{'nwm':'2.0','glofas':'2.2'})

    def test_bad_saved_mean_is_refused_even_with_correct_hash(self):
        self.fixture.create();folder=self.fixture.output/f'origin={ORIGIN}'
        path=folder/'inputs/covariates_forecast_mean.csv';frame=pd.read_csv(path);frame.loc[0,'ppt_mm']+=1;frame.to_csv(path,index=False)
        self.fixture.rehash_member('inputs/covariates_forecast_mean.csv')
        with self.assertRaisesRegex(ValueError,'means disagree'):
            bundle.verify_bundle(folder)

    def test_nonphysical_history_soil_is_refused(self):
        self.fixture.create();folder=self.fixture.output/f'origin={ORIGIN}'
        path=folder/'inputs/covariates_history.csv';frame=pd.read_csv(path);frame.loc[0,'soil_m3_m3']=1.2;frame.to_csv(path,index=False)
        self.fixture.rehash_member('inputs/covariates_history.csv')
        with self.assertRaisesRegex(ValueError,'historical physical covariate'):
            bundle.verify_bundle(folder)

    def test_negative_verification_is_refused(self):
        self.fixture.create();folder=self.fixture.output/f'origin={ORIGIN}'
        path=folder/'verification/usgs_daily.csv';frame=pd.read_csv(path);frame.loc[0,'discharge_cms']=-1;frame.to_csv(path,index=False)
        self.fixture.rehash_member('verification/usgs_daily.csv')
        with self.assertRaisesRegex(ValueError,'Verification observations'):
            bundle.verify_bundle(folder)

    def test_reference_replacement_permission_cannot_be_inserted(self):
        self.fixture.create();folder=self.fixture.output/f'origin={ORIGIN}'
        manifest=bundle.read_json(folder/'bundle_manifest.json');manifest['reference_replacement_authorized']=True
        bundle.atomic_json(folder/'bundle_manifest.json',manifest)
        with self.assertRaisesRegex(ValueError,'executable bundle'):
            bundle.verify_bundle(folder)

    def test_verification_failure_prevents_atomic_publication(self):
        with patch.object(bundle,'verify_bundle',side_effect=ValueError('injected scientific verification failure')):
            with self.assertRaisesRegex(ValueError,'injected scientific'):
                self.fixture.create()
        self.assertFalse((self.fixture.output/f'origin={ORIGIN}').exists())
        self.assertEqual(list(self.fixture.output.iterdir()),[])

    def test_existing_bundle_exact_source_resume_is_allowed(self):
        self.fixture.create()
        self.assertTrue(self.fixture.create()['reused'])

    def test_changed_history_manifest_is_refused_on_resume(self):
        self.fixture.create()
        self.fixture.history_manifest.write_text(self.fixture.history_manifest.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'Supplied history source differs'):
            self.fixture.create()

    def test_replaced_nwm_stage_is_refused_even_with_identical_bytes(self):
        self.fixture.create()
        replacement=self.fixture.root/'replacement_nwm'
        shutil.copytree(self.fixture.nwm,replacement)
        self.fixture.nwm=replacement
        with self.assertRaisesRegex(ValueError,'Supplied NWM source differs'):
            self.fixture.create()

    def test_replaced_gefs_stage_is_refused_even_with_identical_bytes(self):
        self.fixture.create()
        replacement=self.fixture.root/'replacement_gefs'
        shutil.copytree(self.fixture.gefs,replacement)
        self.fixture.gefs=replacement
        with self.assertRaisesRegex(ValueError,'Supplied GEFS source differs'):
            self.fixture.create()

    def test_changed_nwm_matrix_is_refused_with_unchanged_stage_manifest(self):
        self.fixture.create()
        source=self.fixture.nwm/f'origin={ORIGIN}/nws_members.csv'
        frame=pd.read_csv(source);frame.loc[0,'member_01']+=1;frame.to_csv(source,index=False)
        with self.assertRaisesRegex(ValueError,'NWM source stage content changed'):
            self.fixture.create()

    def test_changed_history_component_is_refused_with_unchanged_manifest(self):
        self.fixture.create()
        component=self.fixture.root/'history_ppt.csv'
        component.write_text(component.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'historical component ppt'):
            bundle.verify_bundle(self.fixture.output/f'origin={ORIGIN}')

    def test_changed_glofas_source_is_refused_on_resume(self):
        self.fixture.create()
        source=self.fixture.glofas/f'issue_date={ORIGIN}/glofas_members.csv'
        source.write_text(source.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'Supplied GloFAS source differs'):
            self.fixture.create()

    def test_changed_gefs_native_content_is_refused(self):
        self.fixture.create()
        source=self.fixture.gefs/f'origin={ORIGIN}/native_points.csv'
        source.write_text(source.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'Source hash mismatch'):
            bundle.verify_bundle(self.fixture.output/f'origin={ORIGIN}')

    def test_changed_external_configuration_is_refused(self):
        self.fixture.create()
        self.fixture.config_path.write_text(self.fixture.config_path.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'External source identity changed: configuration'):
            bundle.verify_bundle(self.fixture.output/f'origin={ORIGIN}')

    def test_unqualified_v20_historical_daily_function_cannot_publish(self):
        manifest=bundle.read_json(self.fixture.history_manifest)
        manifest['primary_v20_daily_mean_qualified']=False
        bundle.atomic_json(self.fixture.history_manifest,manifest)
        with self.assertRaisesRegex(ValueError,'v2.0 historical arithmetic daily mean'):
            self.fixture.create()
        self.assertFalse((self.fixture.output/f'origin={ORIGIN}').exists())

    def test_legacy_nwm_log_scale_cannot_publish(self):
        path=self.fixture.nwm/'manifest.json';manifest=bundle.read_json(path)
        manifest['contract']['aggregation_scale']='log1p_cms'
        bundle.atomic_json(path,manifest)
        with self.assertRaisesRegex(ValueError,'qualified physical UTC-day contract'):
            self.fixture.create()
        self.assertFalse((self.fixture.output/f'origin={ORIGIN}').exists())

    def test_wrong_nwm_source_cycle_cannot_publish(self):
        path=self.fixture.nwm/'manifest.json';manifest=bundle.read_json(path)
        manifest['origins'][ORIGIN]['source_issue_hours_utc']=[0]
        bundle.atomic_json(path,manifest)
        with self.assertRaisesRegex(ValueError,'12 UTC source bins'):
            self.fixture.create()
        self.assertFalse((self.fixture.output/f'origin={ORIGIN}').exists())

    def test_incomplete_nwm_bins_cannot_publish(self):
        path=self.fixture.nwm/'manifest.json';manifest=bundle.read_json(path)
        manifest['origins'][ORIGIN]['all_daily_bins_complete']=False
        bundle.atomic_json(path,manifest)
        with self.assertRaisesRegex(ValueError,'12 UTC source bins'):
            self.fixture.create()
        self.assertFalse((self.fixture.output/f'origin={ORIGIN}').exists())


class AssemblyOutputTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.config_path=self.root/'config.json';self.config_path.write_bytes((REPO/'config/origin_input_bundles_20261206.json').read_bytes())
        self.config=bundle.load_configuration(self.config_path)

    def tearDown(self):self.temp.cleanup()

    def test_foreign_stage_is_not_overwritten(self):
        output=self.root/'gefs';output.mkdir();foreign=output/'native.sqlite';foreign.write_bytes(b'existing stage')
        with self.assertRaisesRegex(ValueError,'nonempty foreign'):
            bundle.prepare_assembly_output(output,self.config_path,self.config)
        self.assertEqual(foreign.read_bytes(),b'existing stage')
        self.assertEqual(list(output.iterdir()),[foreign])

    def test_exact_assembly_resume_is_allowed(self):
        output=self.root/'assembly'
        bundle.prepare_assembly_output(output,self.config_path,self.config)
        marker=(output/'assembly_stage.json').read_bytes()
        bundle.prepare_assembly_output(output,self.config_path,self.config)
        self.assertEqual((output/'assembly_stage.json').read_bytes(),marker)

    def test_unknown_file_in_assembly_stage_is_refused(self):
        output=self.root/'assembly';bundle.prepare_assembly_output(output,self.config_path,self.config)
        (output/'unexpected.txt').write_text('preserve')
        with self.assertRaisesRegex(ValueError,'Unknown or symlinked'):
            bundle.prepare_assembly_output(output,self.config_path,self.config)

    def test_fitting_permission_is_refused(self):
        config=self.config.copy();config['permissions']={**config['permissions'],'model_fitting':True}
        bundle.atomic_json(self.config_path,config)
        with self.assertRaisesRegex(ValueError,'executable configuration'):
            bundle.load_configuration(self.config_path)


if __name__=='__main__':unittest.main()
