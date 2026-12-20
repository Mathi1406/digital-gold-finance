export interface User {
  id: number;
  email: string;
  full_name: string;
  mobile_number?: string;
  role_name: string;
  role_display_name: string;
  is_active: boolean;
  is_demo: boolean;
  customer_id?: number | null;
  staff_id?: number | null;
  permissions: string[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface Customer {
  id: number;
  customer_code: string;
  full_name: string;
  mobile_number: string;
  email: string;
  date_of_birth?: string;
  gender?: string;
  address?: string;
  city?: string;
  state?: string;
  pincode?: string;
  registration_date: string;
  customer_type: string;
  customer_status: string;
  assigned_staff_id?: number | null;
  assigned_staff_name?: string | null;
  kyc_status: string;
  verification_status: string;
  verification_date?: string | null;
  document_type?: string | null;
  document_reference?: string | null;
  total_gold_balance: number | string;
  active_accounts_count: number;
  created_at: string;
}

export interface GoldAccount {
  id: number;
  account_code: string;
  account_number: string;
  customer_id: number;
  customer_name?: string;
  customer_code?: string;
  account_type: string;
  gold_purity: string;
  opening_date: string;
  opening_balance: number | string;
  current_balance: number | string;
  total_purchased_gold: number | string;
  total_redeemed_gold: number | string;
  account_status: string;
  current_rate: number | string;
  estimated_value: number | string;
  total_transactions: number;
}

export interface GoldTransaction {
  id: number;
  transaction_code: string;
  gold_account_id: number;
  account_number?: string;
  customer_name?: string;
  transaction_type: string;
  grams: number | string;
  rate_per_gram: number | string;
  amount: number | string;
  balance_before: number | string;
  balance_after: number | string;
  description?: string;
  transaction_date: string;
}

export interface GoldRate {
  id: number;
  rate_code: string;
  metal_type: string;
  purity: string;
  rate_per_gram: number | string;
  effective_date: string;
  effective_time: string;
  status: string;
  is_demo: boolean;
  created_by_name?: string;
}

export interface Product {
  id: number;
  product_code: string;
  name: string;
  category: string;
  metal_type: string;
  purity: string;
  gross_weight: number | string;
  net_weight: number | string;
  stone_weight: number | string;
  making_charges: number | string;
  wastage_percentage: number | string;
  image_url?: string;
  description?: string;
  availability_status: string;
  estimated_price: number | string;
}

export interface OrderItem {
  id: number;
  product_id?: number;
  item_name: string;
  quantity: number;
  weight_grams: number | string;
  rate_per_gram: number | string;
  making_charges: number | string;
  wastage_charges: number | string;
  line_total: number | string;
}

export interface Order {
  id: number;
  order_code: string;
  customer_id: number;
  customer_name?: string;
  customer_code?: string;
  gold_account_id?: number | null;
  order_date: string;
  order_type: string;
  gold_weight: number | string;
  gold_purity: string;
  gold_rate: number | string;
  product_amount: number | string;
  making_charges: number | string;
  wastage_charges: number | string;
  gst_amount: number | string;
  discount_amount: number | string;
  total_amount: number | string;
  payment_status: string;
  order_status: string;
  notes?: string;
  reversal_reason?: string;
  items: OrderItem[];
}

export interface Payment {
  id: number;
  payment_code: string;
  receipt_number: string;
  customer_id: number;
  customer_name?: string;
  order_id?: number | null;
  order_code?: string | null;
  gold_account_id?: number | null;
  scheme_enrolment_id?: number | null;
  payment_date: string;
  payment_amount: number | string;
  payment_method: string;
  transaction_reference?: string;
  payment_status: string;
  collected_by_name?: string;
  is_reconciled: boolean;
  notes?: string;
}

export interface Scheme {
  id: number;
  scheme_code: string;
  scheme_name: string;
  scheme_type: string;
  minimum_amount: number | string;
  maximum_amount: number | string;
  duration_months: number;
  instalment_frequency: string;
  number_of_instalments: number;
  eligibility?: string;
  benefit_percentage: number | string;
  benefit_description?: string;
  gold_purity: string;
  start_date: string;
  status: string;
  enrolments_count: number;
}

export interface SchemeEnrolment {
  id: number;
  scheme_account_code: string;
  customer_id: number;
  customer_name?: string;
  customer_code?: string;
  scheme_id: number;
  scheme_name?: string;
  scheme_type?: string;
  gold_purity?: string;
  benefit_percentage: number | string;
  enrolment_date: string;
  maturity_date: string;
  instalment_amount: number | string;
  total_paid: number | string;
  gold_accumulated: number | string;
  paid_instalments: number;
  outstanding_instalments: number;
  status: string;
}

export interface SchemeInstalment {
  id: number;
  instalment_code: string;
  enrolment_id: number;
  instalment_number: number;
  due_date: string;
  paid_date?: string | null;
  amount: number | string;
  gold_rate: number | string;
  gold_credited: number | string;
  status: string;
}

export interface StaffMember {
  id: number;
  staff_code: string;
  user_id: number;
  full_name: string;
  email: string;
  mobile_number: string;
  role_name: string;
  department: string;
  branch_id?: number | null;
  branch_name?: string | null;
  joining_date: string;
  status: string;
  assigned_customers_count: number;
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  category: string;
  severity: string;
  is_read: boolean;
  link?: string | null;
  created_at: string;
}

export interface ActivityLogItem {
  id: number;
  user_email?: string;
  action: string;
  module: string;
  record_id?: string;
  description: string;
  created_at: string;
}
