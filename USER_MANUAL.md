# Inter Branch — Simple User Manual

Use Inter Branch to record stock movements and service charges between branches,
keep track of what each branch owes, and allocate shared costs to related companies.

## 1. Open the app

Log in to ERPNext and open the **Inter Branch** workspace. You can also use the
search bar to find any screen named in this manual. If a screen is unavailable,
ask your administrator to check your permissions.

The app requires ERPNext and **Business Unit Allocation**. Your administrator
should install compatible versions before you start.

## 2. Set up once

Have your accountant complete this setup before posting transactions.

### Company settings

1. Open **Inter Branch Settings**.
2. Check **Enable Inter-Branch Postings**.
3. In **Companies**, add your company and check **Enabled**.
4. Set the **Cut-over Date**: the date branch posting starts. Leaving it blank
   disables inter-branch posting for that company.
5. Set the **Receivable Parent Group** and **Payable Parent Group**, or have your
   accountant confirm the default Current Assets and Current Liabilities groups.
6. Enable **Auto-create Branch Account Heads**, or enter existing Due-from and
   Due-to accounts in each branch configuration.
7. Confirm the **Service Recovered Account** and **Service Charged Account** for
   service recharges.
8. Save.

**Enforce Branch Dimension** is unchecked by default, so Branch is optional for
accounting postings. Enable it only if your company requires Branch on every posting.
For an existing company, uncheck it in the enabled company row and save to remove
the requirement. Branch-specific transfers and service settlements still need branches.

### Branch configuration

1. Open **Inter Branch Configuration** and click **New**.
2. Choose the **Branch** and **Company**.
3. Add its **Warehouses** and **Cost Centers**; set a **Default Cost Center**.
4. Confirm its **Due-from Account (Asset)** and **Due-to Account (Liability)**,
   or allow the app to create them using the company settings.
5. Save and repeat for each branch.

Each Branch belongs to one Company in this app. If two companies use the same
physical location, create a separate Branch record for each company.

For stock transfers, enable perpetual inventory and ensure the sending and
receiving warehouses resolve to **different stock accounts**. Ask your accountant
to check Warehouse account settings before your first transfer.

## 3. Transfer stock between branches

**Example:** Move 10 items from the Riyadh warehouse to the Jeddah warehouse in
the same company.

1. Open **Inter Branch Stock Transfer** and click **New**.
2. Select **Company**, **Posting Date**, **Source Warehouse**, and **Target Warehouse**.
3. Check the automatically selected source and target branches.
4. Add **Item Code**, **Quantity**, and **UOM** for each item. Enter serial or batch
   details when required for the item.
5. Save, review the items and warehouses, then **Submit**.
6. Open the linked **Stock Entry** and **Journal Entry** to review the result.

The stock entry moves inventory. The companion journal entry records what the
receiving branch owes the sending branch. The accounting value follows stock
valuation; review the posted documents rather than assuming a selling price.

**Return stock:** Open the submitted transfer and choose **Create → Return**.
Review the reversed warehouses and quantities, then save and submit the return.

If there is no linked Journal Entry, ask your accountant to check stock valuation.
The submitted transfer provides **Create Journal Entry** to retry after the cause
is resolved.

## 4. Charge one branch for another branch’s service

**Example:** Riyadh provides SAR 500 of maintenance services to Jeddah.

1. Open **Inter Branch Service Settlement** and click **New**.
2. Choose the **Company** and **Posting Date**.
3. Set **Performing Branch** to Riyadh and **Receiving Branch** to Jeddah.
4. Choose a **Pricing Basis**:

| Pricing basis | What to enter | Example |
|---|---|---|
| Flat Amount | Flat Amount | SAR 500 |
| Hours x Rate | Service rows with Hours and Rate per Hour | 5 × SAR 100 = SAR 500 |
| Cost Plus Percentage | Service rows with Cost Incurred and Mark-up (%) | SAR 400 + 25% = SAR 500 |

5. Review **Total Amount** and the service accounts.
6. Save, then **Submit**. Open the linked **Journal Entry**.

Riyadh records service recovery and an amount due from Jeddah. Jeddah records the
service expense and an amount due to Riyadh. This is an internal recharge, not a
customer sale; exclude Service Recovered from turnover reporting.

## 5. Allocate a shared expense to another company

This workflow uses **Business Unit Allocation** and a **Journal Entry**.
It is separate from a stock transfer or service settlement within one company.

### Set up the relationship

1. Open **Inter Branch Settings → Inter-Company Configuration**.
2. Select Company A in **Configure Company**. Click **Add Other Companies** to
   populate account rows, or add only the related companies you need.
3. In **Company Accounts**, choose Company B and select **Due From Account**
   (Asset) and **Due To Account** (Liability). Both accounts must belong to Company A.
4. Select Company B in the company selector and configure its accounts for Company A.
   Switching companies only filters the display; it does not remove your other rows.
   You must complete both directions before saving. Clear the selector to see all rows.
5. Select Company A again. In **Business Unit Mapping**, add B's unit and choose
   Company B as **Related Company**. Several units may point to the same company.
6. If either account is Receivable or Payable, expand the account row and enter the
   corresponding **Due From Party Type / Party** or **Due To Party Type / Party**.
7. Save. In **Business Unit Allocation**, prepare the allocation rule for Company A
   with the business units and contribution percentages.

For example, Company A's account row for Company B contains **Due From B - A**
and **Due To B - A**. Company B's reverse row contains **Due From A - B** and
**Due To A - B**. Both companies must use the same default currency.

The allocation's Business Unit selects the related company; the company account
row supplies its accounts. Shared expense allocations use Due From, including
credit allocations reversing that expense. The mirror uses the other company's
Due To. For a manually entered payable, select Due To and the mirror uses Due From.

For repayments or reversals, use the account holding the original balance and
reverse its debit/credit direction. The app keeps the counterpart account paired;
it does not switch to a new balance simply because the sign changed. Use **Related
Company Account** on the Journal Entry row to specify the target bank or expense
account when it cannot be inferred.

On upgrade, previous single-account rows are consolidated and their Business Units
move into the separate table. The **Legacy Related Party Account** remains active
until both new accounts are filled. No posted entries or balances are moved. Have
an accountant reconcile legacy balances before changing the account structure.
Existing draft mirror entries still require review; they are not submitted by migration.

### Example: Company A pays a SAR 1,000 software bill

Company A uses 70%; Company B uses 30%.

1. Create a **Journal Entry** in Company A: debit Software Expense SAR 1,000 and
   credit Bank SAR 1,000.
2. On the expense row, select the 70/30 **Business Unit Allocation** rule.
3. Save and review the split rows before submitting.

| Company A’s resulting entry | Debit (SAR) | Credit (SAR) |
|---|---:|---:|
| Software Expense — Company A unit | 700 | |
| Due from Company B | 300 | |
| Bank | | 1,000 |

On submission, the app automatically creates and **submits a Journal Entry in Company B**:

| Company B’s automatic entry | Debit (SAR) | Credit (SAR) |
|---|---:|---:|
| Software Expense — Company B unit | 300 | |
| Due to Company A | | 300 |

The mirror posts to Company B’s ledger immediately. If target-company validation fails,
the source submission fails too; correct the reported issue and retry.
Saving the allocation consumes the rule selection and leaves explicit split rows;
check those rows when making later changes.

## 6. Review branch balances

1. Open **Inter Branch Reconciliation**.
2. Select **Company**, **From Date**, and **To Date**.
3. Review balances between branches and the **Unmatched** column.
4. Investigate non-zero unmatched amounts using the related Journal Entries and
   branch/account mappings before closing the period.

This report reconciles branches within the selected company. Review related-company
balances and mirror entries separately in each company’s accounts.

Manual Journal Entries involving two branches can receive automatic balancing
lines. For entries involving three or more branches, configure a **Bridge Branch**
in company settings and include it in the entry.

## 7. Corrections and common issues

Correct drafts before submission. For submitted transactions, use the original
document’s cancellation/amendment workflow with your accountant. Cancellation can
also cancel linked postings; cancelling a source inter-company Journal Entry
removes its draft mirrors or cancels submitted mirrors.

| Issue | What to check |
|---|---|
| Branch posting is inactive | Global/company Enabled settings and Cut-over Date |
| Wrong or missing Branch | Warehouse mapping in Inter Branch Configuration |
| Stock transfer rejected for stock accounts | Perpetual inventory and distinct warehouse stock accounts |
| Branch belongs to another company | Company on the branch configuration |
| Service settlement cannot post | Service accounts, branch configuration, and entered amounts |
| Related-company allocation cannot post | Business Unit mapping, reverse relationship, and target expense account |
| Related-company expense is missing from the ledger | Whether source submission succeeded and the mirror exists; older draft mirrors still need review |

For the longer in-app guide, open **Inter Branch → User Guide**.
