"""Run from the CreditIQ root. Read profiling metadata and export CSV and Markdown."""
import csv
import json
from pathlib import Path

LABELS = """Loan identifier|Borrower identifier|Listed loan amount|Committed funding|Investor commitment|Scheduled term in months|Annual interest rate (%)|Monthly payment|Lender grade|Grade subdivision|Reported occupation|Employment duration|Housing arrangement|Annual income|Income verification category|Origination month|Recorded repayment outcome|Repayment plan indicator|Listing link|Borrower narrative|Loan purpose|Listing title|Partial postal code|Residence state|Debt to income (%)|30+ day arrears in two years|First reported credit month|Origination FICO lower bound|Origination FICO upper bound|Six-month inquiries excluding auto and mortgage|Months since last delinquency|Months since last public record|Open accounts|Adverse public records|Revolving balance|Revolving utilization (%)|Total credit accounts|Initial listing category|Outstanding principal|Investor principal outstanding|Payments received|Investor payments received|Principal received|Interest received|Late fees received|Post-charge-off recoveries|Recovery collection fees|Last payment month|Last payment amount|Next scheduled payment month|Latest credit pull month|Latest FICO upper bound|Latest FICO lower bound|Nonmedical collections in 12 months|Months since major derogatory event|Policy classification|Individual or joint application|Combined annual income|Joint debt to income (%)|Joint income verification|Currently delinquent accounts|Total collection amount|Current balance across accounts|Accounts opened in six months|Active installment accounts|Installment accounts opened in 12 months|Installment accounts opened in 24 months|Months since newest installment account|Installment balance|Installment utilization (%)|Revolving accounts opened in 12 months|Revolving accounts opened in 24 months|Largest bankcard balance|Overall utilization (%)|Total revolving credit limit|Personal finance inquiries|Finance trades, verify scope|Inquiries in 12 months|Accounts opened in 24 months|Average current balance|Available bankcard credit|Bankcard utilization (%)|Prior charge-offs in 12 months|Past-due amount|Age of oldest installment account (months)|Age of oldest revolving account (months)|Age of newest revolving account (months)|Age of newest account (months)|Mortgage accounts|Months since latest bankcard opening|Months since bankcard delinquency|Months since latest inquiry|Months since revolving delinquency|Accounts ever 120 days overdue|Active bankcards|Active revolving accounts|Satisfactory bankcards|Bankcard accounts|Installment accounts|Open revolving accounts|Revolving accounts|Revolving accounts with balances|Satisfactory accounts|Accounts 120 days overdue, recent updates|Accounts 30 days overdue|Accounts 90+ days overdue in 24 months|Accounts opened in 12 months|Accounts never delinquent (%)|Bankcards above 75% utilization (%)|Public bankruptcy records|Tax liens|Total high credit or limit|Balance excluding mortgages|Total bankcard limit|Installment high credit or limit|Joint revolving balance|Co-applicant FICO lower bound|Co-applicant FICO upper bound|Co-applicant first credit month|Co-applicant six-month inquiries|Co-applicant mortgages|Co-applicant open accounts|Co-applicant revolving utilization (%)|Co-applicant active installment accounts|Co-applicant revolving accounts|Co-applicant charge-offs in 12 months|Co-applicant nonmedical collections in 12 months|Co-applicant months since major derogatory event|Hardship indicator|Hardship arrangement type|Hardship reason|Hardship status|Payment deferral term|Hardship payment amount|Hardship start|Hardship end|Payment plan start|Hardship duration|Days overdue at hardship|Loan status at hardship|Projected additional accrued interest|Hardship payoff balance|Last hardship payment|Funding delivery method|Settlement indicator|Settlement flag date|Settlement status|Settlement date|Settlement amount|Settlement share (%)|Settlement term|Requested amount|Submission date|Application title|Reported risk score, scale needs review|Reported debt to income|Partial postal code|Residence state|Reported employment duration|Application policy code|Observation month|US unemployment rate (%)|Observation quarter|Consumer loan charge-off rate (%)""".split('|')
NAMES = 'Accepted Rejected UNRATE CORCACBS'.split()
RULES = {
    'id':'Check uniqueness across the full file',
    'term':'Parse months and verify 36 or 60',
    'dti':'Review negatives and values above 100. Preserve raw values',
    'annual_inc':'Check for positive income before division',
    'loan_amnt':'Require a positive amount',
    'earliest_cr_line':'Must be no later than issue month',
    'fico_range_low':'Check lower bound against upper bound',
    'fico_range_high':'Check upper bound against lower bound',
    'loan_status':'Use only resolved cases for the initial label',
    'sub_grade':'Check grade prefix and suffix 1 to 5',
    'issue_d':'Parse month and check cohort coverage',
    'observation_date':'Check uniqueness and calendar gaps',
}
KEYS = ['Accepted/id', 'Accepted/member_id', 'Accepted/loan_amnt', 'Accepted/funded_amnt', 'Accepted/funded_amnt_inv', 'Accepted/term', 'Accepted/int_rate', 'Accepted/installment', 'Accepted/grade', 'Accepted/sub_grade', 'Accepted/emp_title', 'Accepted/emp_length', 'Accepted/home_ownership', 'Accepted/annual_inc', 'Accepted/verification_status', 'Accepted/issue_d', 'Accepted/loan_status', 'Accepted/pymnt_plan', 'Accepted/url', 'Accepted/desc', 'Accepted/purpose', 'Accepted/title', 'Accepted/zip_code', 'Accepted/addr_state', 'Accepted/dti', 'Accepted/delinq_2yrs', 'Accepted/earliest_cr_line', 'Accepted/fico_range_low', 'Accepted/fico_range_high', 'Accepted/inq_last_6mths', 'Accepted/mths_since_last_delinq', 'Accepted/mths_since_last_record', 'Accepted/open_acc', 'Accepted/pub_rec', 'Accepted/revol_bal', 'Accepted/revol_util', 'Accepted/total_acc', 'Accepted/initial_list_status', 'Accepted/out_prncp', 'Accepted/out_prncp_inv', 'Accepted/total_pymnt', 'Accepted/total_pymnt_inv', 'Accepted/total_rec_prncp', 'Accepted/total_rec_int', 'Accepted/total_rec_late_fee', 'Accepted/recoveries', 'Accepted/collection_recovery_fee', 'Accepted/last_pymnt_d', 'Accepted/last_pymnt_amnt', 'Accepted/next_pymnt_d', 'Accepted/last_credit_pull_d', 'Accepted/last_fico_range_high', 'Accepted/last_fico_range_low', 'Accepted/collections_12_mths_ex_med', 'Accepted/mths_since_last_major_derog', 'Accepted/policy_code', 'Accepted/application_type', 'Accepted/annual_inc_joint', 'Accepted/dti_joint', 'Accepted/verification_status_joint', 'Accepted/acc_now_delinq', 'Accepted/tot_coll_amt', 'Accepted/tot_cur_bal', 'Accepted/open_acc_6m', 'Accepted/open_act_il', 'Accepted/open_il_12m', 'Accepted/open_il_24m', 'Accepted/mths_since_rcnt_il', 'Accepted/total_bal_il', 'Accepted/il_util', 'Accepted/open_rv_12m', 'Accepted/open_rv_24m', 'Accepted/max_bal_bc', 'Accepted/all_util', 'Accepted/total_rev_hi_lim', 'Accepted/inq_fi', 'Accepted/total_cu_tl', 'Accepted/inq_last_12m', 'Accepted/acc_open_past_24mths', 'Accepted/avg_cur_bal', 'Accepted/bc_open_to_buy', 'Accepted/bc_util', 'Accepted/chargeoff_within_12_mths', 'Accepted/delinq_amnt', 'Accepted/mo_sin_old_il_acct', 'Accepted/mo_sin_old_rev_tl_op', 'Accepted/mo_sin_rcnt_rev_tl_op', 'Accepted/mo_sin_rcnt_tl', 'Accepted/mort_acc', 'Accepted/mths_since_recent_bc', 'Accepted/mths_since_recent_bc_dlq', 'Accepted/mths_since_recent_inq', 'Accepted/mths_since_recent_revol_delinq', 'Accepted/num_accts_ever_120_pd', 'Accepted/num_actv_bc_tl', 'Accepted/num_actv_rev_tl', 'Accepted/num_bc_sats', 'Accepted/num_bc_tl', 'Accepted/num_il_tl', 'Accepted/num_op_rev_tl', 'Accepted/num_rev_accts', 'Accepted/num_rev_tl_bal_gt_0', 'Accepted/num_sats', 'Accepted/num_tl_120dpd_2m', 'Accepted/num_tl_30dpd', 'Accepted/num_tl_90g_dpd_24m', 'Accepted/num_tl_op_past_12m', 'Accepted/pct_tl_nvr_dlq', 'Accepted/percent_bc_gt_75', 'Accepted/pub_rec_bankruptcies', 'Accepted/tax_liens', 'Accepted/tot_hi_cred_lim', 'Accepted/total_bal_ex_mort', 'Accepted/total_bc_limit', 'Accepted/total_il_high_credit_limit', 'Accepted/revol_bal_joint', 'Accepted/sec_app_fico_range_low', 'Accepted/sec_app_fico_range_high', 'Accepted/sec_app_earliest_cr_line', 'Accepted/sec_app_inq_last_6mths', 'Accepted/sec_app_mort_acc', 'Accepted/sec_app_open_acc', 'Accepted/sec_app_revol_util', 'Accepted/sec_app_open_act_il', 'Accepted/sec_app_num_rev_accts', 'Accepted/sec_app_chargeoff_within_12_mths', 'Accepted/sec_app_collections_12_mths_ex_med', 'Accepted/sec_app_mths_since_last_major_derog', 'Accepted/hardship_flag', 'Accepted/hardship_type', 'Accepted/hardship_reason', 'Accepted/hardship_status', 'Accepted/deferral_term', 'Accepted/hardship_amount', 'Accepted/hardship_start_date', 'Accepted/hardship_end_date', 'Accepted/payment_plan_start_date', 'Accepted/hardship_length', 'Accepted/hardship_dpd', 'Accepted/hardship_loan_status', 'Accepted/orig_projected_additional_accrued_interest', 'Accepted/hardship_payoff_balance_amount', 'Accepted/hardship_last_payment_amount', 'Accepted/disbursement_method', 'Accepted/debt_settlement_flag', 'Accepted/debt_settlement_flag_date', 'Accepted/settlement_status', 'Accepted/settlement_date', 'Accepted/settlement_amount', 'Accepted/settlement_percentage', 'Accepted/settlement_term', 'Rejected/Amount Requested', 'Rejected/Application Date', 'Rejected/Loan Title', 'Rejected/Risk_Score', 'Rejected/Debt-To-Income Ratio', 'Rejected/Zip Code', 'Rejected/State', 'Rejected/Employment Length', 'Rejected/Policy Code', 'UNRATE/observation_date', 'UNRATE/UNRATE', 'CORCACBS/observation_date', 'CORCACBS/CORCACBS']

def policy(source, field, missing, n):
    if source == 'Rejected':
        return 'Separate sample', 'No observed repayment label'
    if source != 'Accepted':
        return 'Context only', RULES.get(field, 'Verify release dates and vintage before joining')
    if field == 'loan_status':
        return 'Target only', RULES[field]
    if field.startswith(('last_', 'next_', 'out_prncp','total_pymnt','total_rec_', 'hardship','settlement','debt_settlement','deferral','payment_plan','orig_projected')) or field in ('recoveries','collection_recovery_fee','pymnt_plan'):
        return 'Exclude', 'Servicing or later information can leak outcomes'
    if field in ('id','member_id','url','desc','zip_code','addr_state','emp_title','title'):
        return 'Exclude', RULES.get(field,'Identifier, location or text. Review privacy and proxies')
    if missing == n:
        return 'Hold', 'No sample values. Check coverage across cohorts'
    if field in ('delinq_2yrs','inq_last_6mths'):
        return 'Review', 'Check for a nonnegative integer at application'
    return 'Review', RULES.get(field,'Confirm definition and availability before scoring')

def build(folder):
    profiles=json.loads((folder/'data_profiles.json').read_text())
    rows=[]
    for p in profiles:
        n=p['sample_rows']
        source=p['file_name'].split('_')[0].split('.')[0]
        source=source.capitalize() if source.islower() else source
        if n<=0 or len(p['columns'])!=p['column_count']:
            raise ValueError('Check sample size or column count')
        for c in p['columns']:
            field=c['column_name']
            m,u=c['missing_count'],c['unique_non_null_values']
            if not (0<=m<=n and 0<=u<=n-m):
                raise ValueError(field)
            rows.append([source,field,c['inferred_dtype'],n,m,m/n,u,*policy(source,field,m,n)])
    lookup=dict(zip(KEYS,LABELS,strict=True))
    keys=[r[0]+'/'+r[1] for r in rows]
    if sorted(keys)!=sorted(lookup):
        raise ValueError('Schema changed. Review field mappings before export.')
    return [[*r[:2],lookup[k],*r[2:]] for r,k in zip(rows,keys)]

if __name__=='__main__':
    folder=Path('outputs')
    rows=build(folder)
    headers=['Source','Field','Working definition','Inferred type','Sample rows','Missing','Missing share','Distinct','Model use','Proposed check or reason']
    with (folder/'dictionary.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)
    with (folder/'dictionary.md').open('w',encoding='utf-8') as f:
        print('# CreditIQ field register\n\nSample statistics only. Definitions and model uses are provisional. Dollar amounts are USD. Distinct counts exclude nulls.\n',file=f)
        print('|'.join(headers),'|'.join(['---']*len(headers)),sep='\n',file=f)
        for row in rows:
            row[6]=format(row[6],'.2%')
            print('|'.join(map(str,row)),file=f)
    print(len(rows),'fields exported')
