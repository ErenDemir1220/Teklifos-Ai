# MVP Veri Modeli

Kullanıcı hesabı işletmeden bağımsızdır. Bireysel kayıt boş işletme oluşturmaz;
kullanıcılar üyelik tablosu üzerinden bir veya daha fazla işletme çalışma
alanına katılır. Tüm ortak veriler `business_id` ile ayrılır.

```mermaid
erDiagram
    USER_ACCOUNT ||--o{ BUSINESS_MEMBERSHIP : joins
    BUSINESS ||--o{ BUSINESS_MEMBERSHIP : contains
    USER_ACCOUNT ||--o{ BUSINESS : administers
    BUSINESS ||--o{ PRODUCT : owns
    PRODUCT ||--o{ PRODUCT_IMAGE_VERSION : versions
    PRODUCT ||--o{ ANALYSIS_RUN : analyzes
    PRODUCT_IMAGE_VERSION ||--o{ ANALYSIS_RUN : supplies
    ANALYSIS_RUN ||--|| ANALYSIS_USAGE_LEDGER : accounts
    CAMPAIGN ||--o| CAMPAIGN_ANALYSIS_LINK : uses
    ANALYSIS_RUN ||--o| CAMPAIGN_ANALYSIS_LINK : supports
    BUSINESS ||--o{ MODEL_TRAINING_CONSENT_EVENT : decides
    BUSINESS ||--o{ CAMPAIGN : owns
    BUSINESS ||--|| BUSINESS_SUBSCRIPTION : uses
    PLAN_DEFINITION ||--o{ BUSINESS_SUBSCRIPTION : defines
    BUSINESS ||--o{ USAGE_EVENT : consumes
    USER_ACCOUNT ||--o{ VERIFICATION_CHALLENGE : verifies
    USER_ACCOUNT ||--o| VERIFIED_PHONE_IDENTITY : owns
    BUSINESS ||--o| FREE_TRIAL_CLAIM : claims
    BUSINESS ||--o{ TEAM_INVITATION : sends
    BUSINESS ||--o{ ACTIVITY_LOG : records
    PRODUCT ||--o{ CAMPAIGN : receives
    CAMPAIGN ||--o{ PUBLIC_COUPON_VIEW : counts
    CAMPAIGN ||--o{ CAMPAIGN_REDEMPTION_REQUEST : protects

    BUSINESS {
        uuid id PK
        string name
        decimal default_profit_target_percentage
        decimal max_automatic_discount_percentage
        uuid admin_user_id
    }
    USER_ACCOUNT {
        uuid id PK
        string email
        string password_hash
    }
    BUSINESS_MEMBERSHIP {
        uuid id PK
        uuid business_id FK
        uuid user_id FK
        string role
        boolean is_active
    }
    PLAN_DEFINITION {
        string code PK
        int product_limit
        int monthly_campaign_recommendation_limit
        int monthly_image_analysis_limit
        int active_qr_campaign_limit
        int team_member_limit
    }
    BUSINESS_SUBSCRIPTION {
        uuid id PK
        uuid business_id FK
        string plan_code FK
        string status
    }
    USAGE_EVENT {
        uuid id PK
        uuid business_id FK
        uuid actor_user_id FK
        string metric
        int quantity
    }
    VERIFICATION_CHALLENGE {
        uuid id PK
        uuid user_id FK
        string channel
        string secret_hash
        string status
        datetime expires_at
    }
    VERIFIED_PHONE_IDENTITY {
        uuid id PK
        string phone_hash
        uuid user_id FK
        datetime verified_at
    }
    FREE_TRIAL_CLAIM {
        uuid id PK
        string phone_hash
        uuid business_id FK
        uuid claimed_by_user_id FK
    }
    REGISTRATION_ATTEMPT {
        uuid id PK
        string ip_hash
        string device_hash
        string outcome
        datetime created_at
    }
    PRODUCT {
        uuid id PK
        uuid business_id FK
        string name
        string category
        decimal price
        decimal cost
        int stock
        decimal profit_target_percentage
        decimal max_automatic_discount_percentage
        string image_url
    }
    PRODUCT_IMAGE_VERSION {
        uuid id PK
        uuid business_id FK
        uuid product_id FK
        int version_number
        int change_number
        string storage_locator
        boolean is_current
        boolean credit_due
    }
    ANALYSIS_RUN {
        uuid id PK
        uuid business_id FK
        uuid product_id FK
        uuid product_image_version_id FK
        string trigger_source
        string analysis_mode
        string status
        json image_analysis
        json ml_prediction
        json analysis_sources
        json warnings
    }
    PRODUCT_ANALYSIS_REQUEST {
        uuid id PK
        uuid business_id FK
        uuid actor_user_id FK
        uuid product_id FK
        uuid analysis_run_id FK
        string idempotency_key_hash
        string status
        json response_snapshot
    }
    FILE_CLEANUP_TASK {
        uuid id PK
        uuid business_id FK
        string storage_locator
        string status
        int attempts
        string last_error
    }
    ANALYSIS_USAGE_LEDGER {
        uuid id PK
        uuid business_id FK
        uuid analysis_run_id FK
        int charged_quantity
        string policy_code
        string reason
    }
    CAMPAIGN_ANALYSIS_LINK {
        uuid id PK
        uuid campaign_id FK
        uuid analysis_run_id FK
    }
    MODEL_TRAINING_CONSENT_EVENT {
        uuid id PK
        uuid business_id FK
        uuid actor_user_id FK
        string decision
        string policy_version
        string notice_sha256
        json scopes
    }
    CAMPAIGN {
        uuid id PK
        uuid business_id FK
        uuid product_id FK
        string status
        string discount_type
        decimal discount_value
        decimal discounted_price
        boolean owner_override
        string public_code UK
        datetime published_at
        int qr_view_count
        int redemption_count
        int sold_quantity
        decimal realized_revenue
        string performance_notes
    }
    PUBLIC_COUPON_VIEW {
        uuid id PK
        uuid campaign_id FK
        string source_hash
        string visitor_hash
        datetime window_started_at
    }
    CAMPAIGN_REDEMPTION_REQUEST {
        uuid id PK
        uuid business_id FK
        uuid actor_user_id FK
        uuid campaign_id FK
        string action
        string idempotency_key_hash
    }
    TEAM_INVITATION {
        uuid id PK
        uuid business_id FK
        uuid invited_by_user_id FK
        string email
        string status
        datetime expires_at
    }
    ACTIVITY_LOG {
        uuid id PK
        uuid business_id FK
        uuid actor_user_id FK
        string action
        string entity_type
        uuid entity_id
    }
```

## Veri ayrımı kuralı

Backend bir ürünü yalnızca oturumu doğrulanmış kullanıcının aktif `business_id`
üyeliğiyle birlikte sorgular. Yalnızca ürün kimliğiyle sorgu yapılmaz. PostgreSQL
ortamında aynı kural daha sonra satır seviyesi güvenlik politikasıyla ikinci kez
korunacaktır.

## Ortak çalışma alanı kuralları

- `Business` ortak ürün ve kampanya havuzudur.
- `admin_user_id` havuzun tek yöneticisini gösterir.
- Kullanıcı ancak aktif bir üyelik/hesap ilişkisi varsa havuzu görebilir.
- Davet e-posta adresine gönderilir ve süresi dolan davet kullanılamaz.
- Ürün ve kampanya sorguları hem `business_id` hem kullanıcı yetkisiyle
  sınırlandırılır.
- Kullanım hakkı bireysel kullanıcıdan değil işletme aboneliğinden düşülür.
- Doğrulanmış telefon sahipliği kalıcı ve JWT anahtarından bağımsız HMAC özetiyle
  tekilleştirilir; açık telefon değeri hak talebi tablosuna yazılmaz.
- Hareket geçmişi ücretsiz planda son 30 günle sınırlıdır; premium planda zaman
  sınırı olmadan sayfalı okunur.
- Ürün, kampanya ve ekip değişiklikleri `ActivityLog` kaydı üretir.
