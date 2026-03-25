"""
MongoDB Logger - Comprehensive real-time logging for CGR Tools
Logs EVERYTHING: sites, APIs, tokens, 3DS, cards, sessions, errors
"""
import datetime
from typing import Optional, Dict, Any, List
from pymongo import MongoClient, DESCENDING
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

# MongoDB connection settings
MONGO_URI = "mongodb://localhost:27017/"
DB_NAME = "cgr_tools"

# Collection names
COL_SITES = "sites"                  # All discovered sites
COL_APIS = "apis"                    # All APIs (active/passive)
COL_TOKENS = "tokens"                # Token extraction logs
COL_3DS_CHECKS = "3ds_checks"        # 3DS validation logs
COL_CARD_CHECKS = "card_checks"      # Card check results (TG bot + checker)
COL_DORKS = "dork_results"           # Dork search results
COL_SESSIONS = "sessions"            # Dorking/checking sessions
COL_VERIFICATIONS = "verifications"  # Site verification logs
COL_ERRORS = "errors"                # Error logs
COL_ACTIVITY = "activity"            # Real-time activity feed

_client: Optional[MongoClient] = None
_db = None
_enabled = True


def _get_db():
    """Get MongoDB database connection (lazy init)"""
    global _client, _db, _enabled
    
    if not _enabled:
        return None
    
    if _db is not None:
        return _db
    
    try:
        _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        _client.admin.command('ping')
        _db = _client[DB_NAME]
        print(f"[MongoDB] Connected to {MONGO_URI}{DB_NAME}")
        _create_indexes()
        return _db
    except (ConnectionFailure, ServerSelectionTimeoutError) as e:
        print(f"[MongoDB] Connection failed: {e}")
        print("[MongoDB] Logging disabled - MongoDB not available")
        _enabled = False
        return None
    except Exception as e:
        print(f"[MongoDB] Unexpected error: {e}")
        _enabled = False
        return None


def _create_indexes():
    """Create indexes for better query performance"""
    if _db is None:
        return
    
    try:
        # Sites collection
        _db[COL_SITES].create_index("domain", unique=True)
        _db[COL_SITES].create_index("discovered_at")
        _db[COL_SITES].create_index("has_iyzico")
        _db[COL_SITES].create_index("has_token")
        _db[COL_SITES].create_index("platform")
        _db[COL_SITES].create_index("is_verified")
        
        # APIs collection
        _db[COL_APIS].create_index("domain", unique=True)
        _db[COL_APIS].create_index("status")
        _db[COL_APIS].create_index("platform")
        _db[COL_APIS].create_index("is_3ds")
        _db[COL_APIS].create_index("created_at")
        
        # Tokens collection
        _db[COL_TOKENS].create_index("domain")
        _db[COL_TOKENS].create_index("extracted_at")
        _db[COL_TOKENS].create_index("status")
        
        # 3DS checks
        _db[COL_3DS_CHECKS].create_index("domain")
        _db[COL_3DS_CHECKS].create_index("checked_at")
        _db[COL_3DS_CHECKS].create_index("is_3ds")
        
        # Card checks
        _db[COL_CARD_CHECKS].create_index("checked_at")
        _db[COL_CARD_CHECKS].create_index("result_type")
        _db[COL_CARD_CHECKS].create_index("card_bin")
        _db[COL_CARD_CHECKS].create_index("api_domain")
        
        # Dork results
        _db[COL_DORKS].create_index("query")
        _db[COL_DORKS].create_index("searched_at")
        
        # Sessions
        _db[COL_SESSIONS].create_index("started_at")
        _db[COL_SESSIONS].create_index("type")
        
        # Verifications
        _db[COL_VERIFICATIONS].create_index("domain")
        _db[COL_VERIFICATIONS].create_index("verified_at")
        
        # Activity feed (capped collection for real-time)
        _db[COL_ACTIVITY].create_index("timestamp")
        _db[COL_ACTIVITY].create_index("type")
        
    except Exception as e:
        print(f"[MongoDB] Index creation error: {e}")


def is_connected() -> bool:
    """Check if MongoDB is connected"""
    return _get_db() is not None


def disable():
    """Disable MongoDB logging"""
    global _enabled
    _enabled = False


def enable():
    """Enable MongoDB logging"""
    global _enabled, _db
    _enabled = True
    _db = None


def _now():
    """Get current UTC timestamp"""
    return datetime.datetime.utcnow()


# ==================== ACTIVITY FEED (Real-time) ====================

def log_activity(activity_type: str, message: str, data: Dict[str, Any] = None):
    """Log to real-time activity feed"""
    db = _get_db()
    if db is None:
        return
    
    try:
        doc = {
            "timestamp": _now(),
            "type": activity_type,
            "message": message,
            "data": data or {}
        }
        db[COL_ACTIVITY].insert_one(doc)
    except Exception:
        pass


# ==================== SITE LOGGING ====================

def log_site_discovered(domain: str, source: str = "dork", source_dork: str = None):
    """Log a newly discovered site"""
    db = _get_db()
    if db is None:
        return
    
    try:
        doc = {
            "domain": domain,
            "discovered_at": _now(),
            "source": source,
            "source_dork": source_dork,
            "is_verified": False,
            "has_iyzico": None,
            "has_token": None,
            "token": None,
            "platform": None,
            "is_3ds": None,
            "3ds_status": None,
            "last_checked": None,
            "check_count": 0
        }
        db[COL_SITES].update_one(
            {"domain": domain},
            {"$setOnInsert": doc},
            upsert=True
        )
        log_activity("site_discovered", f"New site: {domain}", {"domain": domain, "source": source})
    except Exception:
        pass


def log_site_verified(domain: str, has_iyzico: bool, platform: str = None):
    """Log iyzico verification result for a site"""
    db = _get_db()
    if db is None:
        return
    
    try:
        update_data = {
            "is_verified": True,
            "has_iyzico": has_iyzico,
            "verified_at": _now()
        }
        if platform:
            update_data["platform"] = platform
        
        db[COL_SITES].update_one(
            {"domain": domain},
            {"$set": update_data},
            upsert=True
        )
        
        # Log to verifications collection
        db[COL_VERIFICATIONS].insert_one({
            "domain": domain,
            "verified_at": _now(),
            "has_iyzico": has_iyzico,
            "platform": platform
        })
        
        status = "✓ iyzico" if has_iyzico else "✗ no iyzico"
        log_activity("site_verified", f"{domain}: {status}", {
            "domain": domain, 
            "has_iyzico": has_iyzico,
            "platform": platform
        })
    except Exception:
        pass


def log_site_platform_detected(domain: str, platform: str):
    """Log detected platform for a site"""
    db = _get_db()
    if db is None:
        return
    
    try:
        db[COL_SITES].update_one(
            {"domain": domain},
            {"$set": {"platform": platform, "platform_detected_at": _now()}},
            upsert=True
        )
        log_activity("platform_detected", f"{domain}: {platform}", {"domain": domain, "platform": platform})
    except Exception:
        pass


def log_sites_batch(domains: List[str], source: str = "dork"):
    """Log multiple sites at once"""
    db = _get_db()
    if db is None or not domains:
        return
    
    try:
        now = _now()
        docs = [
            {
                "domain": d,
                "discovered_at": now,
                "source": source,
                "is_verified": False,
                "has_iyzico": None,
                "has_token": None,
                "platform": None
            }
            for d in domains
        ]
        db[COL_SITES].insert_many(docs, ordered=False)
        log_activity("sites_batch", f"+{len(domains)} sites from {source}", {"count": len(domains), "source": source})
    except Exception:
        pass


# ==================== API LOGGING ====================

def log_api_created(domain: str, token: str, price: float, is_3ds: bool, 
                    platform: str = None, status: str = "active"):
    """Log API creation"""
    db = _get_db()
    if db is None:
        return
    
    try:
        doc = {
            "domain": domain,
            "created_at": _now(),
            "token": token[:50] if token else None,
            "price": price,
            "is_3ds": is_3ds,
            "platform": platform,
            "status": status,
            "check_count": 0,
            "last_check": None,
            "live_count": 0,
            "dead_count": 0,
            "declined_count": 0
        }
        db[COL_APIS].update_one(
            {"domain": domain},
            {"$set": doc},
            upsert=True
        )
        
        # Update site record
        db[COL_SITES].update_one(
            {"domain": domain},
            {"$set": {
                "has_api": True,
                "api_created_at": _now(),
                "is_3ds": is_3ds,
                "platform": platform
            }}
        )
        
        ds_str = "3DS" if is_3ds else "NON-3DS"
        log_activity("api_created", f"API: {domain} ({ds_str}) {price}TL", {
            "domain": domain,
            "price": price,
            "is_3ds": is_3ds,
            "platform": platform
        })
    except Exception as e:
        print(f"[MongoDB] API creation log error: {e}")


def log_api_status_change(domain: str, old_status: str, new_status: str, reason: str = None):
    """Log API status change (active/passive)"""
    db = _get_db()
    if db is None:
        return
    
    try:
        db[COL_APIS].update_one(
            {"domain": domain},
            {
                "$set": {
                    "status": new_status,
                    "status_changed_at": _now(),
                    "status_change_reason": reason
                },
                "$push": {
                    "status_history": {
                        "from": old_status,
                        "to": new_status,
                        "reason": reason,
                        "at": _now()
                    }
                }
            }
        )
        log_activity("api_status_change", f"{domain}: {old_status} → {new_status}", {
            "domain": domain,
            "old_status": old_status,
            "new_status": new_status,
            "reason": reason
        })
    except Exception:
        pass


def log_api_disabled(domain: str, reason: str):
    """Log API being disabled"""
    log_api_status_change(domain, "active", "passive", reason)


def log_api_enabled(domain: str):
    """Log API being enabled"""
    log_api_status_change(domain, "passive", "active", "manually enabled")


# ==================== TOKEN LOGGING ====================

def log_token_result(domain: str, token: str = None, status: str = "success", 
                     error: str = None, price: float = None, platform: str = None,
                     elapsed_ms: int = 0):
    """Log token extraction result"""
    db = _get_db()
    if db is None:
        return
    
    try:
        doc = {
            "domain": domain,
            "extracted_at": _now(),
            "status": status,
            "token": token[:50] if token else None,
            "token_length": len(token) if token else 0,
            "error": error,
            "price": price,
            "platform": platform,
            "elapsed_ms": elapsed_ms
        }
        db[COL_TOKENS].insert_one(doc)
        
        # Update site record
        update_data = {
            "has_token": status == "success" and token is not None,
            "token_extracted_at": _now(),
            "last_checked": _now()
        }
        if token:
            update_data["token"] = token[:50]
        if price:
            update_data["last_price"] = price
        if platform:
            update_data["platform"] = platform
            
        db[COL_SITES].update_one(
            {"domain": domain},
            {"$set": update_data, "$inc": {"check_count": 1}}
        )
        
        if status == "success" and token:
            price_str = f" {price}TL" if price else ""
            log_activity("token_success", f"TOKEN: {domain}{price_str}", {
                "domain": domain, "price": price, "platform": platform
            })
        else:
            log_activity("token_fail", f"TOKEN FAIL: {domain} ({error})", {
                "domain": domain, "error": error
            })
    except Exception as e:
        print(f"[MongoDB] Token log error: {e}")


# ==================== 3DS CHECK LOGGING ====================

def log_3ds_check(domain: str, token: str, result: str, raw_response: str = None,
                  price_used: float = None, elapsed_ms: int = 0):
    """Log 3DS validation result"""
    db = _get_db()
    if db is None:
        return
    
    try:
        # Parse result
        is_3ds = None
        result_type = "unknown"
        if "3DS : 0" in result or "CLOSED ALL BANKS" in result:
            is_3ds = False
            result_type = "3ds_off"
        elif "3DS : 1" in result:
            is_3ds = True
            result_type = "3ds_on"
        elif "TOKEN_INVALID" in result:
            result_type = "token_invalid"
        elif "UNKNOWN" in result:
            result_type = "unknown"
        elif "FAIL" in result:
            result_type = "fail"
        
        doc = {
            "domain": domain,
            "checked_at": _now(),
            "token": token[:50] if token else None,
            "result": result,
            "result_type": result_type,
            "is_3ds": is_3ds,
            "price_used": price_used,
            "raw_response": raw_response[:500] if raw_response else None,
            "elapsed_ms": elapsed_ms
        }
        db[COL_3DS_CHECKS].insert_one(doc)
        
        # Update site record
        db[COL_SITES].update_one(
            {"domain": domain},
            {"$set": {
                "3ds_status": result,
                "is_3ds": is_3ds,
                "3ds_checked_at": _now()
            }}
        )
        
        if is_3ds is True:
            log_activity("3ds_on", f"3DS ON: {domain}", {"domain": domain})
        elif is_3ds is False:
            log_activity("3ds_off", f"3DS OFF: {domain} ✓", {"domain": domain})
        else:
            log_activity("3ds_check", f"3DS {result_type}: {domain}", {"domain": domain, "result": result})
    except Exception as e:
        print(f"[MongoDB] 3DS check log error: {e}")


# ==================== CARD CHECK LOGGING ====================

def log_card_check(card: str, mm: str, yy: str, cvv: str, api_domain: str, price: float,
                   result: str, response_msg: str = None, elapsed_ms: int = 0,
                   user_id: int = None, source: str = "telegram"):
    """Log card check from Telegram bot or Checker - stores FULL card data"""
    db = _get_db()
    if db is None:
        return
    
    try:
        # Determine result type
        result_upper = result.upper()
        if "LIVE" in result_upper or "CHARGED" in result_upper or "NSF" in result_upper:
            result_type = "live"
        elif "DEAD" in result_upper or "INVALID" in result_upper or "EXPIRED" in result_upper:
            result_type = "dead"
        elif "DECLINED" in result_upper:
            result_type = "declined"
        elif "3DS" in result_upper:
            result_type = "3ds"
        elif "ERROR" in result_upper or "FAIL" in result_upper:
            result_type = "error"
        else:
            result_type = "unknown"
        
        # Store FULL card data - no censoring
        doc = {
            "checked_at": _now(),
            "card": card,
            "mm": mm,
            "yy": yy,
            "cvv": cvv,
            "card_full": f"{card}|{mm}|{yy}|{cvv}",
            "card_bin": card[:6] if len(card) >= 6 else card,
            "api_domain": api_domain,
            "price": price,
            "result": result,
            "result_type": result_type,
            "response_msg": response_msg[:200] if response_msg else None,
            "elapsed_ms": elapsed_ms,
            "user_id": user_id,
            "source": source
        }
        db[COL_CARD_CHECKS].insert_one(doc)
        
        # Update API stats
        inc_field = f"{result_type}_count"
        db[COL_APIS].update_one(
            {"domain": api_domain},
            {
                "$inc": {"check_count": 1, inc_field: 1},
                "$set": {"last_check": _now()}
            }
        )
        
        # Activity log (masked for display only)
        card_masked = f"{card[:6]}****{card[-4:]}" if len(card) >= 10 else card
        if result_type == "live":
            log_activity("card_live", f"🟢 LIVE: {card_masked} @ {api_domain}", {
                "card_full": f"{card}|{mm}|{yy}|{cvv}", "api": api_domain, "price": price, "result": result
            })
        elif result_type == "dead":
            log_activity("card_dead", f"🔴 DEAD: {card_masked} @ {api_domain}", {
                "card_full": f"{card}|{mm}|{yy}|{cvv}", "api": api_domain, "result": result
            })
        elif result_type == "declined":
            log_activity("card_declined", f"🟠 DECLINED: {card_masked} @ {api_domain}", {
                "card_full": f"{card}|{mm}|{yy}|{cvv}", "api": api_domain, "result": result
            })
        elif result_type == "3ds":
            log_activity("card_3ds", f"🔵 3DS: {card_masked} @ {api_domain}", {
                "card_full": f"{card}|{mm}|{yy}|{cvv}", "api": api_domain
            })
    except Exception as e:
        print(f"[MongoDB] Card check log error: {e}")


# ==================== DORK LOGGING ====================

def log_dork_result(query: str, domains_found: List[str], new_domains: List[str], 
                    session_id: str = None, elapsed_ms: int = 0):
    """Log a single dork search result"""
    db = _get_db()
    if db is None:
        return
    
    try:
        doc = {
            "query": query,
            "searched_at": _now(),
            "total_found": len(domains_found),
            "new_found": len(new_domains),
            "domains": list(domains_found)[:100],
            "new_domains": list(new_domains),
            "elapsed_ms": elapsed_ms,
            "session_id": session_id
        }
        db[COL_DORKS].insert_one(doc)
        
        if new_domains:
            log_activity("dork_result", f"+{len(new_domains)} from: {query[:50]}", {
                "query": query, "new_count": len(new_domains)
            })
    except Exception:
        pass


# ==================== SESSION LOGGING ====================

def log_session_start(session_type: str, config: Dict[str, Any] = None) -> Optional[str]:
    """Log start of a dorking/checking session"""
    db = _get_db()
    if db is None:
        return None
    
    try:
        doc = {
            "type": session_type,
            "started_at": _now(),
            "status": "running",
            "config": config or {},
            "stats": {}
        }
        result = db[COL_SESSIONS].insert_one(doc)
        session_id = str(result.inserted_id)
        
        log_activity("session_start", f"Session started: {session_type}", {
            "session_id": session_id, "type": session_type, "config": config
        })
        return session_id
    except Exception as e:
        print(f"[MongoDB] Session start log error: {e}")
        return None


def log_session_end(session_id: str, stats: Dict[str, Any] = None):
    """Log end of a session"""
    db = _get_db()
    if db is None or not session_id:
        return
    
    try:
        from bson import ObjectId
        db[COL_SESSIONS].update_one(
            {"_id": ObjectId(session_id)},
            {
                "$set": {
                    "ended_at": _now(),
                    "status": "completed",
                    "stats": stats or {}
                }
            }
        )
        log_activity("session_end", f"Session completed", {"session_id": session_id, "stats": stats})
    except Exception as e:
        print(f"[MongoDB] Session end log error: {e}")


def log_session_update(session_id: str, stats: Dict[str, Any]):
    """Update session stats in real-time"""
    db = _get_db()
    if db is None or not session_id:
        return
    
    try:
        from bson import ObjectId
        db[COL_SESSIONS].update_one(
            {"_id": ObjectId(session_id)},
            {"$set": {"stats": stats, "last_update": _now()}}
        )
    except Exception:
        pass


# ==================== ERROR LOGGING ====================

def log_error(error_type: str, message: str, context: Dict[str, Any] = None):
    """Log an error"""
    db = _get_db()
    if db is None:
        return
    
    try:
        doc = {
            "type": error_type,
            "message": message,
            "context": context or {},
            "logged_at": _now()
        }
        db[COL_ERRORS].insert_one(doc)
        log_activity("error", f"ERROR: {error_type} - {message[:50]}", context)
    except Exception:
        pass


# ==================== STATS / QUERIES ====================

def get_stats() -> Dict[str, Any]:
    """Get overall statistics"""
    db = _get_db()
    if db is None:
        return {"error": "MongoDB not connected"}
    
    try:
        return {
            "total_sites": db[COL_SITES].count_documents({}),
            "verified_sites": db[COL_SITES].count_documents({"is_verified": True}),
            "sites_with_iyzico": db[COL_SITES].count_documents({"has_iyzico": True}),
            "sites_with_token": db[COL_SITES].count_documents({"has_token": True}),
            "total_apis": db[COL_APIS].count_documents({}),
            "active_apis": db[COL_APIS].count_documents({"status": "active"}),
            "passive_apis": db[COL_APIS].count_documents({"status": "passive"}),
            "3ds_on_apis": db[COL_APIS].count_documents({"is_3ds": True}),
            "3ds_off_apis": db[COL_APIS].count_documents({"is_3ds": False}),
            "total_dork_searches": db[COL_DORKS].count_documents({}),
            "total_token_extractions": db[COL_TOKENS].count_documents({}),
            "successful_tokens": db[COL_TOKENS].count_documents({"status": "success"}),
            "total_3ds_checks": db[COL_3DS_CHECKS].count_documents({}),
            "total_card_checks": db[COL_CARD_CHECKS].count_documents({}),
            "live_cards": db[COL_CARD_CHECKS].count_documents({"result_type": "live"}),
            "dead_cards": db[COL_CARD_CHECKS].count_documents({"result_type": "dead"}),
            "declined_cards": db[COL_CARD_CHECKS].count_documents({"result_type": "declined"}),
            "platforms": {
                "woocommerce": db[COL_SITES].count_documents({"platform": "woocommerce"}),
                "shopify": db[COL_SITES].count_documents({"platform": "shopify"}),
                "opencart": db[COL_SITES].count_documents({"platform": "opencart"}),
                "wix": db[COL_SITES].count_documents({"platform": "wix"}),
                "iyzico_direct": db[COL_SITES].count_documents({"platform": "iyzico"}),
            }
        }
    except Exception as e:
        return {"error": str(e)}


def get_recent_activity(limit: int = 50) -> List[Dict]:
    """Get recent activity feed"""
    db = _get_db()
    if db is None:
        return []
    
    try:
        cursor = db[COL_ACTIVITY].find().sort("timestamp", DESCENDING).limit(limit)
        return list(cursor)
    except Exception:
        return []


def get_recent_sites(limit: int = 20) -> List[Dict]:
    """Get recently discovered sites"""
    db = _get_db()
    if db is None:
        return []
    
    try:
        cursor = db[COL_SITES].find().sort("discovered_at", DESCENDING).limit(limit)
        return list(cursor)
    except Exception:
        return []


def get_apis(status: str = None) -> List[Dict]:
    """Get APIs, optionally filtered by status"""
    db = _get_db()
    if db is None:
        return []
    
    try:
        query = {"status": status} if status else {}
        cursor = db[COL_APIS].find(query).sort("created_at", DESCENDING)
        return list(cursor)
    except Exception:
        return []


def get_live_cards(limit: int = 50) -> List[Dict]:
    """Get recent live card checks"""
    db = _get_db()
    if db is None:
        return []
    
    try:
        cursor = db[COL_CARD_CHECKS].find({"result_type": "live"}).sort("checked_at", DESCENDING).limit(limit)
        return list(cursor)
    except Exception:
        return []


def get_card_checks_by_bin(card_bin: str, limit: int = 100) -> List[Dict]:
    """Get card checks for a specific BIN"""
    db = _get_db()
    if db is None:
        return []
    
    try:
        cursor = db[COL_CARD_CHECKS].find({"card_bin": card_bin}).sort("checked_at", DESCENDING).limit(limit)
        return list(cursor)
    except Exception:
        return []


def get_api_stats(domain: str) -> Dict[str, Any]:
    """Get stats for a specific API"""
    db = _get_db()
    if db is None:
        return {}
    
    try:
        api = db[COL_APIS].find_one({"domain": domain})
        if api:
            api["_id"] = str(api["_id"])
        return api or {}
    except Exception:
        return {}
