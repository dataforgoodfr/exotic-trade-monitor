resource "clevercloud_cellar" "storage" {
  name   = "storage-prod"
  region = "par"
  lifecycle {
    prevent_destroy = true
  }
}

resource "clevercloud_cellar_bucket" "database_bucket" {
  cellar_id = clevercloud_cellar.storage.id
  id        = "duckdb"
  lifecycle {
    prevent_destroy = true
  }
}

resource "clevercloud_cellar_bucket" "extract_bucket" {
  cellar_id = clevercloud_cellar.storage.id
  id        = "extract"
  lifecycle {
    prevent_destroy = true
  }
}

resource "clevercloud_cellar" "storage_stg" {
  name   = "storage-stg"
  region = "par"
  lifecycle {
    prevent_destroy = true
  }
}

resource "clevercloud_cellar_bucket" "database_bucket_stg" {
  cellar_id = clevercloud_cellar.storage_stg.id
  id        = "duckdb-stg"
  lifecycle {
    prevent_destroy = true
  }
}

resource "clevercloud_cellar_bucket" "extract_bucket_stg" {
  cellar_id = clevercloud_cellar.storage_stg.id
  id        = "extract-stg"
  lifecycle {
    prevent_destroy = true
  }
}
