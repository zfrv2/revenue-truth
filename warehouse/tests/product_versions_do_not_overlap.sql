select a.sku from {{ ref('dim_product') }} a join {{ ref('dim_product') }} b
  on a.sku = b.sku and a.product_key < b.product_key and a.valid_from < b.valid_to and b.valid_from < a.valid_to
