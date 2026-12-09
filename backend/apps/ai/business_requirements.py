"""Business requirement understanding for general consultation (no provider call).

Turns informal visitor language ("I want to maintain employee and timesheet") into
business requirement concepts. The vocabulary below is general business knowledge:
it names business needs and how such needs are usually solved. It never names a
CALDIM product; products are matched separately against their own catalog entries,
published documents and approved evidence (apps/ai/solution_recommendation.py).
"""
import difflib
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class Concept:
    id: str
    label: str
    order: int                         # position in a combined end-to-end workflow
    patterns: Tuple[str, ...]          # regex fragments for visitor wording (English, Tamil, common variants)
    fuzzy: Tuple[str, ...]             # single words tolerant to spelling mistakes
    match_terms: Tuple[str, ...]       # terms used to find this need in product information
    definition: str
    challenges: Tuple[str, ...]
    solution: str
    modules: Tuple[Tuple[str, str], ...]
    functions: Tuple[str, ...]
    workflow: Tuple[str, ...]
    benefits: Tuple[str, ...]
    questions: Tuple[str, ...]
    related: Tuple[str, ...] = ()     # optional needs worth confirming, never assumed


CONCEPTS: Tuple[Concept, ...] = (
    Concept(
        'employee_management', 'Employee management', 10,
        (r'employees?', r'staff', r'workforce', r'personnel', r'employee (?:master|records?|data|details|profiles?|lifecycle)',
         r'hr (?:records?|system|software|management)', r'human resources?', r'onboarding', r'ஊழியர்\w*', r'பணியாளர்\w*'),
        ('employee', 'employees', 'staff', 'workforce', 'personnel'),
        ('employee', 'staff', 'workforce', 'personnel', 'human resource', 'hrms', 'employee onboarding', 'department', 'designation', 'employee master', 'human capital'),
        'Employee management keeps one reliable record for every employee: personal and job details, department, '
        'role, reporting manager and status from joining to exit.',
        ('Employee details are spread across spreadsheets and paper files',
         'Reporting lines, roles and departments are hard to keep current'),
        'a central employee master that every other workforce process (time, leave, payroll) reads from',
        (('Employee master', 'Stores personal, job and contact details for each employee'),
         ('Organisation structure', 'Departments, designations and reporting managers'),
         ('Employee lifecycle', 'Joining, transfers, role changes and exit'),
         ('Roles and access', 'Who can view or approve what')),
        ('Add and update employee profiles and documents', 'Assign departments, designations and reporting managers',
         'Record joining, transfers and exits', 'Search and export employee lists'),
        ('HR creates the employee record and assigns department, role and reporting manager',),
        ('One trusted source of employee information', 'Fewer errors when other processes reuse employee data',
         'Clear reporting lines for approvals'),
        ('How many employees and locations do you need to manage?',
         'Do employees need self-service access to update their own details?'),
        ('attendance', 'leave'),
    ),
    Concept(
        'timesheet', 'Timesheet management', 30,
        (r'time ?sheets?', r'time[- ]?tracking', r'track(?:ing)? (?:working |work )?hours', r'work(?:ing)? hours',
         r'hours? (?:logging|log|entry)', r'project (?:hours|time)', r'billable hours', r'நேர ?அட்டவணை'),
        ('timesheet', 'timesheets'),
        ('timesheet', 'time sheet', 'time tracking', 'time tracker', 'work log', 'effort', 'billable', 'project time', 'working hours'),
        'A timesheet records the hours each employee spends on work, often split by project or task, so that '
        'managers can approve them and the hours can be used for billing, costing or payroll.',
        ('Hours are collected late or inconsistently',
         'Managers cannot easily see or approve time spent on each project or task'),
        'a timesheet process where employees log hours against projects or tasks and managers approve them',
        (('Timesheet entry', 'Daily or weekly hour entry by employee, project and task'),
         ('Projects and tasks', 'The projects, tasks or cost codes that time is booked against'),
         ('Timesheet approval', 'Manager review, approval or rejection with comments'),
         ('Timesheet reports', 'Hours by employee, project and period')),
        ('Log daily or weekly hours against projects and tasks', 'Submit timesheets for approval',
         'Approve, reject or return timesheets with comments', 'Report hours by employee, project and period'),
        ('The employee records working hours against projects or tasks',
         'The employee submits the timesheet for the period',
         'The reporting manager reviews, approves or returns it',
         'Approved hours are available for reports, costing or payroll'),
        ('Accurate hours by employee and project', 'Faster approvals with a clear audit trail',
         'Reliable data for billing, costing or payroll'),
        ('Do you track time against projects or tasks, or only total working hours?',
         'Who approves timesheets, and is there more than one approval level?'),
        ('attendance', 'payroll'),
    ),
    Concept(
        'attendance', 'Attendance tracking', 20,
        (r'attendance', r'check[- ]?ins?', r'clock[- ]?(?:in|out)', r'punch(?:es|ing)?',
         r'வருகை\w*'),
        ('attendance',),
        ('attendance', 'check-in', 'clock-in', 'punch', 'shift', 'roster', 'biometric'),
        'Attendance tracking records when employees start and finish work and compares it with their shifts.',
        ('Manual registers make late arrivals and absences hard to track',
         'Attendance does not match the hours used for payroll'),
        'an attendance record captured each day and checked against shifts and rosters',
        (('Attendance capture', 'Daily check-in and check-out records'),
         ('Shifts and rosters', 'Planned working hours for each employee'),
         ('Attendance regularisation', 'Corrections for missed or wrong punches, with approval')),
        ('Record check-in and check-out', 'Assign shifts and rosters', 'Request and approve attendance corrections',
         'Report late arrivals, absences and overtime'),
        ('The employee checks in and out each working day',
         'Attendance is compared with the assigned shift'),
        ('A clear daily attendance record', 'Less manual reconciliation'),
        ('How do employees record attendance today: register, web, mobile or devices?',),
        ('leave', 'payroll'),
    ),
    Concept(
        'leave', 'Leave management', 25,
        (r'leaves?(?! (?:it|this|that|them|me))', r'time[- ]off', r'vacations?', r'absences?', r'holidays?', r'விடுப்பு\w*'),
        (),
        ('leave', 'time off', 'vacation', 'absence', 'holiday', 'accrual'),
        'Leave management handles leave types, balances, requests and approvals.',
        ('Leave balances are tracked manually and disputes are common',),
        'a leave process with defined leave types, balances and manager approval',
        (('Leave policy', 'Leave types, entitlements and accrual rules'),
         ('Leave requests', 'Application, approval and cancellation'),
         ('Leave balances', 'Available, used and carried-forward leave')),
        ('Apply for leave', 'Approve or reject leave requests', 'View leave balances', 'Maintain the holiday calendar'),
        ('The employee applies for leave and the manager approves it',
         'The leave balance is updated'),
        ('Transparent leave balances', 'Consistent application of leave rules'),
        ('Which leave types and approval rules do you follow?',),
        ('payroll',),
    ),
    Concept(
        'payroll', 'Payroll processing', 40,
        (r'payroll', r'salar(?:y|ies)', r'wages?', r'pay ?slips?', r'சம்பளம்\w*'),
        ('payroll', 'salary'),
        ('payroll', 'salary', 'wage', 'payslip', 'pay slip', 'statutory', 'compensation'),
        'Payroll calculates each employee\'s pay from attendance, leave and salary rules, including deductions.',
        ('Salary calculation is manual and error-prone', 'Attendance and leave data must be re-entered for payroll'),
        'a payroll run that uses approved attendance, leave and salary structures',
        (('Salary structure', 'Earnings and deduction components'),
         ('Payroll run', 'Monthly calculation and review'),
         ('Payslips and reports', 'Payslips, statutory and bank reports')),
        ('Define salary components', 'Run and review monthly payroll', 'Issue payslips', 'Produce statutory reports'),
        ('Payroll is calculated from approved attendance, leave and salary rules',
         'Payslips and reports are issued'),
        ('Consistent, traceable salary calculation', 'Less re-entry of attendance and leave data'),
        ('Which statutory deductions apply to your payroll?',),
    ),
    Concept(
        'shift_scheduling', 'Shift scheduling', 18,
        (r'shifts?', r'rosters?', r'duty (?:schedule|chart)', r'work schedules?', r'ஷிப்ட்\w*'),
        (),
        ('shift', 'roster', 'scheduling'),
        'Shift scheduling plans who works when, so that busy hours are covered.',
        ('Staff are not available when the work peaks',),
        'a simple roster showing who is working each day and shift',
        (('Roster', 'Who works which shift'), ('Shift changes', 'Swaps and replacements')),
        ('Plan the weekly roster', 'Swap or replace a shift'),
        ('The manager publishes the roster', 'Changes are recorded as they happen'),
        ('Can simplify staff scheduling',),
        ('How many shifts do you run in a day?',),
        ('attendance',),
    ),
    Concept(
        'stock_alerts', 'Low-stock email alerts', 22,
        (r'low[- ]stock', r'reorder (?:alerts?|reminders?|notifications?)', r'stock (?:alerts?|notifications?)'),
        (),
        ('low stock', 'low-stock', 'stock alert', 'reorder alert', 'minimum stock'),
        'A low-stock alert tells you when an item falls to the minimum quantity you have set, so you can reorder in time.',
        ('Items run out before anyone notices',),
        'a minimum quantity for each item, with an email to you when stock reaches it',
        (('Minimum levels', 'The reorder point for each item'), ('Email alerts', 'Who is told, and when')),
        ('Set a minimum quantity per item', 'Receive an email when an item runs low'),
        ('Stock falls to the minimum you set', 'An email tells you which item to reorder'),
        ('Helps reduce the risk of running out',),
        ('Who should receive the low-stock email, and should suppliers get it too?',),
        ('inventory',),
    ),
    Concept(
        'maintenance_alerts', 'Maintenance reminders', 31,
        (r'maintenance (?:alerts?|reminders?|notifications?)', r'service reminders?'),
        (),
        ('maintenance alert', 'maintenance reminder', 'service reminder', 'maintenance notification'),
        'A maintenance reminder tells the right person before a service is due.',
        ('Service dates are missed',),
        'reminders sent before each planned service is due',
        (('Reminders', 'Who is told before a service is due'),),
        ('Receive reminders for due services',),
        ('A service date approaches', 'A reminder is sent to the technician'),
        ('Helps reduce missed services',),
        ('How far ahead should the reminder arrive?',),
        ('maintenance',),
    ),
    Concept(
        'notifications', 'Automatic notifications', 48,
        (r'automatic (?:alerts?|notifications?|e-?mails?)',),
        (),
        ('notification', 'email alert', 'automatic email'),
        'Automatic notifications send a message when something needs attention.',
        ('Important events are noticed late',),
        'messages sent automatically when something needs your attention',
        (('Notification rules', 'Which events send a message, and to whom'),),
        ('Choose which events send a message',),
        ('An event you care about happens', 'The right person receives a message'),
        ('Helps people act sooner',),
        ('Which events should send a message, and to whom?',),
    ),
    Concept(
        'recruitment', 'Recruitment', 5,
        (r'recruit\w*', r'hiring', r'hire', r'candidates?', r'applicants?', r'job (?:openings?|postings?)',
         r'talent acquisition', r'\bats\b', r'applicant\s*tracking', r'resume\s*(?:screening|parsing|shortlisting)',
         r'interview\s*(?:scheduling|automation|pipeline)', r'shortlist\w*', r'offer\s*(?:letter|management)'),
        ('recruitment', 'recruiting', 'hiring', 'ats'),
        ('recruit', 'recruitment', 'hiring', 'candidate', 'applicant', 'talent acquisition', 'interview', 'job opening',
         'ats', 'resume screening', 'interview scheduling', 'offer management', 'shortlisting'),
        'Recruitment manages job openings, candidates and interviews until an offer is accepted.',
        ('Candidate information is scattered across email and spreadsheets',),
        'a recruitment pipeline from job opening to offer',
        (('Job openings', 'Positions and requirements'), ('Candidate pipeline', 'Applications, screening and interviews'),
         ('Offers', 'Offer approval and acceptance')),
        ('Publish job openings', 'Track candidates through stages', 'Schedule interviews and record feedback'),
        ('A job opening is created and candidates apply', 'Candidates are screened and interviewed',
         'The selected candidate receives an offer and becomes an employee'),
        ('A clear hiring pipeline', 'Faster, better documented hiring decisions'),
        ('How many positions do you typically hire for each month?',),
        ('employee_management',),
    ),
    Concept(
        'inventory', 'Inventory and stock control', 20,
        (r'stocks?(?! market)', r'inventor(?:y|ies)', r'skus?', r'stock levels?', r'இருப்பு\w*', r'சரக்கு\w*'),
        ('inventory', 'stock'),
        ('inventory', 'stock', 'sku', 'reorder', 'stock level', 'item master'),
        'Inventory control keeps accurate quantities of each item by location, with movements and reorder levels.',
        ('Stock counts do not match the system', 'Shortages are found too late'),
        'an inventory ledger that records every receipt, movement and issue by item and location',
        (('Item master', 'Items, units and categories'), ('Stock ledger', 'Receipts, transfers and issues by location'),
         ('Reorder planning', 'Minimum levels and replenishment')),
        ('Record receipts, transfers and issues', 'View stock by item and location', 'Set reorder levels',
         'Run stock counts and adjustments'),
        ('Goods are received and recorded against the item', 'Stock is moved, issued or counted',
         'Reorder alerts trigger replenishment'),
        ('Accurate, current stock levels', 'Fewer shortages and excess stock'),
        ('How many items and storage locations do you manage?',),
        ('warehouse', 'procurement'),
    ),
    Concept(
        'expiry_tracking', 'Batch and expiry tracking', 21,
        (r'expir(?:y|ation|ing|ed)', r'shelf[- ]?life', r'perishables?', r'best[- ]?before', r'\bfefo\b',
         r'batch(?:es)?\s+(?:tracking|expiry|numbers?)'),
        ('expiry', 'expiration', 'perishable'),
        ('expiry', 'expiration', 'shelf life', 'fefo', 'batch expiry', 'perishable', 'best before'),
        'Batch and expiry tracking records each batch with its manufacture or expiry date so older stock is used or sold first and expired items are flagged before waste occurs.',
        ('Perishable stock expires before it is noticed', 'Manual shelf checks miss upcoming expiry dates'),
        'batch-level expiry tracking with first-expired-first-out (FEFO) usage and early expiry alerts',
        (('Batch & expiry log', 'Batch numbers, received dates and expiry dates'),
         ('Expiry alerts', 'Early warnings before ingredients or goods expire'),
         ('Wastage tracking', 'Recording spoiled or expired stock separately from sales')),
        ('Record batch and expiry dates at receiving', 'Use oldest-expiring batches first (FEFO)',
         'Receive early alerts before items expire', 'Log wastage separately from regular usage'),
        ('A batch arrives and its expiry date is recorded', 'The team uses the earliest-expiring batch first',
         'Items nearing expiry trigger an alert so they can be used or discounted in time'),
        ('Less spoilage and wastage', 'Safer stock rotation'),
        ('Do you track expiry dates for raw ingredients, finished goods, or both?',),
        ('inventory', 'stock_alerts'),
    ),
    Concept(
        'warehouse', 'Warehouse operations', 25,
        (r'warehous\w*', r'godowns?', r'storage locations?', r'\bbins?\b', r'picking', r'packing', r'dispatch\w*',
         r'கிடங்கு\w*'),
        ('warehouse',),
        ('warehouse', 'wms', 'bin', 'putaway', 'put-away', 'picking', 'dispatch', 'godown'),
        'Warehouse operations cover receiving, put-away, storage locations, picking, packing and dispatch.',
        ('Items are hard to locate in the warehouse', 'Dispatch errors and delays'),
        'a warehouse process with defined locations and recorded receiving, picking and dispatch steps',
        (('Receiving and put-away', 'Inbound goods to storage locations'), ('Location management', 'Zones, racks and bins'),
         ('Picking and dispatch', 'Order picking, packing and shipping')),
        ('Receive goods and assign locations', 'Pick and pack orders', 'Dispatch with documents'),
        ('Goods are put away to defined locations', 'Orders are picked, packed and dispatched'),
        ('Faster, more accurate order fulfilment', 'Better use of storage space'),
        ('Do you use barcodes or another way to identify items and locations?',),
        ('inventory', 'transport'),
    ),
    Concept(
        'transport', 'Transport and delivery', 45,
        (r'transport\w*', r'fleet', r'deliver(?:y|ies)', r'shipments?', r'routes? planning', r'logistics', r'vehicles?'),
        ('transport', 'logistics'),
        ('transport', 'tms', 'fleet', 'delivery', 'shipment', 'route', 'vehicle', 'freight'),
        'Transport management plans deliveries, vehicles and routes and tracks shipments to the customer.',
        ('Deliveries are planned manually', 'Customers lack delivery status'),
        'planned deliveries with tracked shipment status',
        (('Shipment planning', 'Loads, vehicles and routes'), ('Delivery tracking', 'Status until proof of delivery')),
        ('Plan shipments and vehicles', 'Track delivery status', 'Record proof of delivery'),
        ('Shipments are planned and assigned to vehicles', 'Delivery is tracked to completion'),
        ('Better delivery planning and visibility',),
        ('Do you run your own fleet or use transporters?',),
    ),
    Concept(
        'procurement', 'Purchasing and purchase orders', 15,
        (r'purchase orders?', r'\bpo\b', r'procurement', r'purchas(?:e|ing)', r'rfqs?', r'requisitions?',
         r'quotations? from suppliers?', r'கொள்முதல்\w*'),
        ('procurement', 'purchasing'),
        ('purchase order', 'procurement', 'purchasing', 'rfq', 'requisition', 'purchase'),
        'Procurement takes a need from requisition through quotations and approval to a purchase order and receipt.',
        ('Purchase approvals are slow and undocumented', 'Quotations are hard to compare'),
        'a procurement workflow from requisition and quotation to approved purchase order',
        (('Requisitions', 'Internal purchase requests'), ('Quotations', 'RFQs and comparison of supplier quotes'),
         ('Purchase orders', 'Approval and issue of POs'), ('Goods receipt', 'Matching receipts to POs')),
        ('Raise purchase requisitions', 'Request and compare supplier quotations', 'Approve and issue purchase orders',
         'Track deliveries against orders'),
        ('A purchase requisition is raised', 'Supplier quotations are requested and compared',
         'The purchase order is approved and issued', 'Goods are received against the order'),
        ('Controlled, auditable purchasing', 'Better supplier price comparison'),
        ('How many approval levels do purchase orders need?',),
        ('supplier', 'inventory'),
    ),
    Concept(
        'supplier', 'Supplier management', 16,
        (r'suppliers?', r'vendors?', r'சப்ளையர்\w*'),
        ('supplier', 'vendor'),
        ('supplier', 'vendor', 'scorecard'),
        'Supplier management keeps supplier records, performance and approvals in one place.',
        ('Supplier details and performance are not tracked consistently',),
        'a supplier register with evaluation of price, quality and delivery',
        (('Supplier register', 'Supplier details, categories and documents'),
         ('Supplier evaluation', 'Price, quality and delivery performance')),
        ('Register and approve suppliers', 'Track supplier performance', 'Compare suppliers for each purchase'),
        ('Suppliers are registered and approved',),
        ('Better supplier selection and accountability',),
        ('Do you need to rate suppliers on quality and delivery?',),
        ('procurement',),
    ),
    Concept(
        'asset_management', 'Asset management', 10,
        (r'assets?', r'equipment', r'machine(?:s|ry)?', r'asset register', r'சொத்து\w*'),
        ('asset', 'assets', 'equipment'),
        ('asset', 'equipment', 'machine', 'asset register', 'depreciation'),
        'Asset management keeps a register of company assets with their location, condition and history.',
        ('Asset details and locations are not recorded reliably',),
        'an asset register that records each asset, its location, owner and history',
        (('Asset register', 'Asset details, location and owner'), ('Asset history', 'Movements and condition over time')),
        ('Register assets', 'Track location and custody', 'View asset history'),
        ('Each asset is registered with its location and owner',),
        ('Complete visibility of company assets',),
        ('How many assets and sites do you manage?',),
        ('maintenance',),
    ),
    Concept(
        'maintenance', 'Maintenance management', 30,
        (r'maint(?:e|a)nance', r'breakdowns?', r'repairs?', r'work orders?', r'preventive', r'servic(?:e|ing) schedules?',
         r'பராமரிப்பு\w*'),
        ('maintenance',),
        ('maintenance', 'breakdown', 'repair', 'work order', 'preventive', 'downtime'),
        'Maintenance management plans preventive work and handles breakdown requests through work orders.',
        ('Breakdowns are handled reactively', 'Maintenance history is not available'),
        'preventive schedules and breakdown work orders recorded against each asset',
        (('Preventive maintenance', 'Planned schedules by asset'), ('Work orders', 'Breakdown requests, assignment and closure'),
         ('Maintenance history', 'Work done, parts and downtime')),
        ('Plan preventive maintenance', 'Raise and assign work orders', 'Record work done and close orders'),
        ('A breakdown or scheduled task creates a work order', 'A technician completes the work and closes the order',
         'Maintenance history is updated for the asset'),
        ('Less unplanned downtime', 'A traceable maintenance history'),
        ('Do you need preventive schedules, breakdown handling, or both?',),
        ('asset_management',),
    ),
    Concept(
        'steel_estimation', 'Steel quantity and weight calculation', 10,
        (r'steel', r'(?:steel )?weights?', r'stairs?', r'railings?', r'fabricat\w*', r'structural', r'take-?offs?',
         r'எஃகு\w*'),
        ('steel', 'fabrication', 'structural'),
        ('steel', 'stair', 'railing', 'fabrication', 'structural', 'take-off', 'takeoff', 'detailing', 'weight'),
        'Steel calculation works out quantities and weights of steel members from the design, as the basis for '
        'material and fabrication costing.',
        ('Weight and quantity calculations are manual and slow', 'Errors in take-off lead to wrong estimates'),
        'calculated steel quantities and weights from the design inputs',
        (('Quantity take-off', 'Members, sizes and lengths from the design'),
         ('Weight calculation', 'Steel weight by member and assembly')),
        ('Enter or import member details', 'Calculate quantities and weights', 'Review results by assembly'),
        ('Design inputs are entered or imported', 'Quantities and steel weights are calculated'),
        ('Faster, consistent quantity and weight calculation',),
        ('What do you fabricate most often: structures, stairs, railings or miscellaneous steel?',),
        ('estimation',),
    ),
    Concept(
        'estimation', 'Estimation and quotations', 20,
        (r'estimat\w*', r'quot(?:e|es|ation|ations)(?! from suppliers?)', r'costing', r'bill of quantities', r'boq',
         r'bids?', r'tenders?', r'மதிப்பீடு\w*'),
        ('estimate', 'estimation', 'quotation', 'costing'),
        ('estimate', 'estimation', 'quotation', 'costing', 'pricing', 'bid', 'boq', 'cost sheet'),
        'Estimation turns quantities, material rates and labour into a cost and a customer quotation.',
        ('Estimates take too long and vary between estimators',),
        'estimates built from calculated quantities, current rates and labour, turned into quotations',
        (('Rates and pricing', 'Material, labour and finish rates'), ('Estimate builder', 'Costs from quantities and rates'),
         ('Quotation output', 'Customer-ready estimate documents')),
        ('Maintain material and labour rates', 'Build and revise estimates', 'Export quotations'),
        ('Costs are built from quantities, rates and labour', 'The estimate is reviewed and issued as a quotation'),
        ('Consistent, faster estimates',),
        ('Do your estimates need versioning or approval before they are sent?',),
    ),
    Concept(
        'project_management', 'Project tracking', 35,
        (r'projects? (?:tracking|management|portfolio|status|progress)', r'milestones?', r'portfolio', r'track(?:ing)? projects?'),
        (),
        ('project tracking', 'portfolio', 'milestone', 'project management', 'gantt'),
        'Project tracking follows projects through milestones, resources and progress.',
        ('Project status is not visible in one place',),
        'project plans with milestones and progress reporting',
        (('Projects and milestones', 'Plans, owners and dates'), ('Progress reporting', 'Status and dashboards')),
        ('Create projects and milestones', 'Track progress', 'Report project status'),
        ('Projects are planned with milestones', 'Progress is updated and reported'),
        ('Clear project visibility',),
        ('How many projects do you run at the same time?',),
    ),
    Concept(
        'retail_commerce', 'Retail and online selling', 30,
        (r'e-?commerce', r'online (?:store|shop|selling|orders?)', r'\bpos\b', r'point of sale', r'sell(?:ing)? online',
         r'catalogue|catalog'),
        ('ecommerce', 'retail'),
        ('ecommerce', 'e-commerce', 'online store', 'retail', 'cart', 'checkout', 'storefront', 'point of sale'),
        'Retail and online selling covers the product catalogue, orders, payments and fulfilment.',
        ('Online and store sales are managed separately',),
        'a storefront with catalogue, orders and fulfilment',
        (('Catalogue', 'Products and prices'), ('Orders and checkout', 'Cart, payment and order status')),
        ('Publish products and prices', 'Take and track orders'),
        ('The customer places an order', 'The order is fulfilled and delivered'),
        ('More sales channels with one order process',),
        ('Do you sell online, in stores, or both?',),
    ),
    Concept(
        'interior_projects', 'Interior design projects', 30,
        (r'interiors?', r'interior design', r'fit-?outs?', r'turnkey'),
        ('interior',),
        ('interior', 'fit-out', 'turnkey', 'site execution'),
        'Interior project management covers design, quotations, procurement and site execution.',
        ('Design changes and site progress are hard to coordinate',),
        'a project flow from design and quotation to site execution',
        (('Design and quotation', 'Designs, BOQ and quotes'), ('Site execution', 'Tasks and progress on site')),
        ('Prepare designs and quotations', 'Track site progress'),
        ('The design is approved and quoted', 'Work is executed and tracked on site'),
        ('Better coordinated interior projects',),
        ('Do you handle design, execution, or both?',),
    ),
    Concept(
        'appointments', 'Appointment booking and customer service', 20,
        (r'salons?', r'spa', r'beauty', r'appointments?', r'bookings?', r'clinic', r'patients?', r'hospital'),
        ('salon', 'appointment', 'booking'),
        ('salon', 'spa', 'beauty', 'appointment', 'booking', 'clinic', 'patient', 'hospital', 'stylist'),
        'Appointment-based businesses manage bookings, staff calendars, customer history and service records.',
        ('Bookings are managed by phone and paper', 'Customer history is not available at the next visit'),
        'online booking with staff calendars and customer service history',
        (('Booking', 'Online and walk-in appointments'), ('Customer history', 'Previous services and preferences'),
         ('Staff calendar', 'Availability and assignments')),
        ('Book and reschedule appointments', 'Keep customer service history', 'Manage staff availability'),
        ('The customer books a slot', 'The service is delivered and recorded'),
        ('Fewer missed bookings', 'More personalised service'),
        ('Which part do you want to improve first: booking, customer history, or staff scheduling?',),
    ),
    Concept(
        'ai_assistant', 'AI-assisted customer interaction', 50,
        (r'\bai\b', r'artificial intelligence', r'chat ?bot', r'recommendation engine', r'virtual assistant'),
        (),
        ('artificial intelligence', 'chatbot', 'virtual assistant'),
        'AI can assist customers or staff, for example by answering questions or suggesting services from history.',
        ('Staff spend time on repetitive customer questions',),
        'an AI assistant connected to your service and customer data',
        (('AI assistant', 'Answers questions and suggests next steps'),),
        ('Answer routine customer questions', 'Suggest services from history'),
        ('The AI assistant handles routine questions and hands over to staff when needed',),
        ('Faster responses to routine questions',),
        ('What should the AI do for your customers or staff?',),
    ),
)

BY_ID: Dict[str, Concept] = {c.id: c for c in CONCEPTS}

_SOLUTION_CUES = re.compile(
    r"\b(?:want|wants|wanted|need|needs|needed|require[sd]?|looking for|maintain\w*|manag\w*|track\w*|automat\w*|"
    r"digiti[sz]\w*|implement\w*|software|system|solution|tool|platform|app|application|help me|set up|setup|"
    r"replace|improve|streamline|handle|calculate|prepare|plan)\b|வேண்டும்|தேவை|பண்ண|செய்ய", re.I)
_INFO_QUESTION = re.compile(r"^\s*(?:what\s+(?:is|are|'s|does)|what's|define|meaning of|explain what|"
                            r"tell me what|who is)\b", re.I)
_KNOW_ONLY = re.compile(r'\b(?:know|learn|understand)\s+(?:about|what)\b', re.I)
_ADVICE = re.compile(r'^\s*how\s+(?:can|do|could|should)\s+(?:i|we)\s+(?:improve|optimi[sz]e|reduce|increase)\b', re.I)
# "I have ... problems" with nothing asked for yet is diagnosed first.
_DIAGNOSE = re.compile(r'^(?!.*\b(?:want|need|require|looking for|software|system|solution)\b)\s*'
                       r'(?:i|we)\s+(?:have|am having|are having|face|are facing)\b.*\b(?:problems?|issues?)\b', re.I)
_CORRECTION = re.compile(
    r"\b(?:not|no|don'?t|do not|doesn'?t|without|instead of|except|remove|drop|skip|exclude|no longer)\s+"
    r"(?:need\s+|want\s+|require\s+|have\s+|include\s+|any\s+|the\s+|a\s+)*(?P<what>[\w\s-]{3,40})", re.I)
_INTEGRATION = re.compile(r'\b(?:integrat\w*|connect\w*|sync\w*|link\w*)\s+(?:it\s+|this\s+|them\s+)?(?:with|to)\s+'
                          r'(?:our\s+|my\s+|the\s+|an?\s+)?(?:existing\s+)?([A-Za-z][\w&.,/\- ]{1,60}?)(?=[.?!;]|$)', re.I)
_GENERIC_SYSTEM_WORDS = {'it', 'this', 'them', 'system', 'systems', 'software', 'erp', 'existing system', 'other systems'}


_ALERT = re.compile(r'\b(?:alerts?|notif\w*|trig+ers?|remind\w*)\b|\be-?mails?\s+(?:me\s+|us\s+)?(?:when|if)\b|'
                    r'\b(?:when|if)\b[^.?!]{0,40}\be-?mails?\b|எச்சரிக்கை', re.I)
ALERT_IDS = ('stock_alerts', 'maintenance_alerts', 'notifications')
# The visitor's line of business, used for wording, examples and product relevance.
_BUSINESS = (
    ('grocery store', r'grocer\w*|kirana|super ?market|provision store|மளிகை'),
    ('fruit shop', r'\bfruit\s+(?:shop|store|mart|market|stand)\b|\bproduce\s+(?:shop|store)\b'),
    ('bakery', r'\bbaker(?:y|ies)\b|\bpatisserie\b'),
    ('pharmacy', r'\bpharmac(?:y|ies)\b|\bchemist\b|\bmedical\s+shop\b'),
    ('restaurant', r'restaurant|caf[eé]\b|canteen'),
    ('salon', r'salons?|beauty parlou?r|\bspa\b'),
    ('clinic', r'clinic|hospital'),
    ('shop', r'\bshop\b|retail (?:store|business|outlet)|boutique|\bmy store\b|showroom'),
    ('fabrication business', r'fabricat\w*'),
    ('factory', r'factory|manufactur\w*|production unit'),
    ('warehouse business', r'distribut(?:or|ion) (?:business|company)|3pl'),
    ('construction business', r'construction|building contractor'),
    ('school', r'\bschool\b|college'),
    ('farm', r'\bfarm\b|dairy'),
)
SHOP_LIKE = frozenset({'grocery store', 'fruit shop', 'bakery', 'pharmacy', 'restaurant', 'salon', 'shop'})
_DETAIL = re.compile(r'\bin detail\b|\bdetailed\b|\b(?:full|complete|comprehensive)\b[^.?!]{0,20}\b(?:details?|explanation|guide|'
                     r'solution|information)\b|\bcomprehensive(?:ly)?\b|\beverything about\b|\bstep[- ]by[- ]step\b|விரிவாக', re.I)
_EXPLAIN = re.compile(r'^\s*(?:please\s+|can you\s+|could you\s+)?(?:explain|describe|teach me)\b', re.I)
_OWN_NEED = re.compile(r'\b(?:my|our|i need|i want|we need|we want|i have|we have|software|system|solution)\b', re.I)


def facts_in(text: str) -> dict:
    """Only what the visitor actually said about their business."""
    low = (text or '').casefold()
    facts = {}
    for label, pattern in _BUSINESS:
        if re.search(pattern, low):
            facts['business'] = label
            break
    people = re.search(r'\b(\d{1,5})\s*(?:\+\s*)?(?:employees?|staff|people|workers|members)\b', low)
    if people:
        facts['employees'] = int(people.group(1))
    if re.search(r'\bsmall\b|\bsingle (?:store|shop|outlet)\b|சிறிய', low):
        facts['small'] = True
    return facts


def _alert_for(ids, text: str) -> str:
    if {'inventory', 'warehouse'} & set(ids) or re.search(r'\bstock\b', text or '', re.I):
        return 'stock_alerts'
    if {'asset_management', 'maintenance'} & set(ids):
        return 'maintenance_alerts'
    return 'notifications'


@dataclass
class Requirement:
    id: str
    label: str
    explicit: bool = True

    def as_dict(self):
        return {'id': self.id, 'label': self.label, 'explicit': self.explicit}


@dataclass
class Understanding:
    requirements: List[Requirement] = field(default_factory=list)
    optional: List[Requirement] = field(default_factory=list)
    removed: List[str] = field(default_factory=list)
    integrations: List[str] = field(default_factory=list)
    solution_intent: bool = False
    informational: bool = False
    changed: bool = False
    facts: dict = field(default_factory=dict)
    detail: bool = False

    @property
    def concepts(self) -> List[Concept]:
        return [BY_ID[r.id] for r in self.requirements if r.id in BY_ID]

    def as_dict(self):
        return {'requirements': [r.as_dict() for r in self.requirements],
                'optional': [r.as_dict() for r in self.optional],
                'integrations': list(self.integrations), 'removed': list(self.removed),
                'solution_intent': self.solution_intent, 'informational': self.informational,
                'facts': dict(self.facts)}


def _words(text: str) -> List[str]:
    return re.findall(r'[a-z]{4,}', text.casefold())


def concepts_in(text: str) -> List[str]:
    """Concept ids mentioned in text, in order of first mention; tolerant to typos."""
    low = ' ' + (text or '').casefold() + ' '
    hits: Dict[str, int] = {}
    for c in CONCEPTS:
        for p in c.patterns:
            m = re.search(r'(?<![\w])' + p + r'(?![\w])', low) if not p.startswith('\\b') else re.search(p, low)
            if m:
                hits[c.id] = min(hits.get(c.id, 10 ** 6), m.start())
    words = _words(low)
    for c in CONCEPTS:
        if c.id in hits:
            continue
        for w in words:
            if any(len(f) >= 6 and difflib.SequenceMatcher(None, w, f).ratio() >= 0.84 for f in c.fuzzy):
                hits[c.id] = low.find(w)
                break
    # "AI system for my salon": the business need leads; the AI concept alone is too vague to match products.
    return [cid for cid, _ in sorted(hits.items(), key=lambda kv: kv[1])]


def _corrected(text: str) -> List[str]:
    """Concepts the visitor explicitly removes ("we don't need payroll", "instead of leave")."""
    out = []
    for m in _CORRECTION.finditer(text or ''):
        out.extend(concepts_in(m.group('what')))
        if _ALERT.search(m.group('what')):
            out.extend(ALERT_IDS)
    return out


def integrations_in(text: str) -> List[str]:
    names = []
    for m in _INTEGRATION.finditer(text or ''):
        for part in re.split(r',|/|\band\b|\bor\b', m.group(1)):
            name = re.sub(r'\b(?:system|software|application|app)s?\b', '', part, flags=re.I).strip(' .')
            if name and name.casefold() not in _GENERIC_SYSTEM_WORDS and name not in names and len(name) <= 40:
                names.append(name)
    return names


def understand_message(text: str, previous: Optional[dict] = None) -> Understanding:
    """Requirements for this turn, carrying forward and correcting earlier confirmed requirements."""
    previous = previous or {}
    prev_ids = [r['id'] for r in previous.get('requirements', []) if isinstance(r, dict) and r.get('id') in BY_ID]
    removed = _corrected(text)
    mentioned = [cid for cid in concepts_in(text) if cid not in removed]
    if 'ai_assistant' in mentioned and len(mentioned) > 1:
        mentioned.remove('ai_assistant')
    ids = [cid for cid in prev_ids if cid not in removed] + [cid for cid in mentioned if cid not in prev_ids]
    if _ALERT.search(text or '') and not set(ALERT_IDS) & set(ids) and not set(ALERT_IDS) & set(removed):
        ids.append(_alert_for(ids, text))
        mentioned.append(ids[-1])
    u = Understanding()
    u.facts = {**(previous.get('facts') or {}), **facts_in(text)}
    u.detail = bool(_DETAIL.search(text or ''))
    u.requirements = [Requirement(cid, BY_ID[cid].label, True) for cid in ids]
    u.removed = [BY_ID[cid].label for cid in removed if cid in prev_ids or cid in BY_ID]
    u.integrations = list(dict.fromkeys(list(previous.get('integrations') or []) + integrations_in(text)))
    optional_ids = []
    for c in u.concepts:
        for rel in c.related:
            if rel not in ids and rel not in removed and rel not in optional_ids:
                optional_ids.append(rel)
    u.optional = [Requirement(cid, BY_ID[cid].label, False) for cid in optional_ids[:3]]
    u.informational = bool(_INFO_QUESTION.search(text or '')) and not re.search(
        r'\b(?:maintain|manage|need|software|system|solution|implement|automate|track)\b', text or '', re.I)
    if _KNOW_ONLY.search(text or '') and not re.search(
            r'\b(?:maintain|manage|need|software|system|solution|implement|automate|track)\b', text or '', re.I):
        u.informational = True
    # "Explain payroll in detail" asks to understand a topic, not to buy a system.
    if not prev_ids and _EXPLAIN.search(text or '') and not _OWN_NEED.search(text or ''):
        u.informational = True
    u.solution_intent = bool(u.requirements) and not u.informational and (
        bool(_SOLUTION_CUES.search(text or '')) or bool(prev_ids) or len(mentioned) >= 2)
    # A first "how can we improve ...?" asks for advice, not a system: no unsolicited recommendation.
    if not prev_ids and (_ADVICE.search(text or '') or _DIAGNOSE.search(text or '')):
        u.solution_intent = False
    u.changed = set(ids) != set(prev_ids)
    return u


def workflow_steps(concepts: Sequence[Concept]) -> List[str]:
    steps = []
    for c in sorted(concepts, key=lambda c: c.order):
        for s in c.workflow:
            if s not in steps:
                steps.append(s)
    return steps
