READ_PATHS = {
    "search_albums": "albums",
    "get_album_detail": "albums/{albumId}",
    "list_tracks": "albums/{albumId}/tracks",
    "recommend_albums": "albums",
    "get_membership": "me",
    "get_user_profile": "me",
    "list_vip_plans": "vip-plans",
    "list_orders": "orders",
    "get_order": "orders/{orderId}",
    "get_playback_history": "playback-history",
    "get_listening_progress": "listening-progress",
    "get_refundable_items": "orders/{orderId}/refundable-items",
    "list_refunds": "refunds",
    "list_tickets": "support-tickets",
    "get_ticket": "support-tickets/{ticketId}",
}
WRITE_PATHS = {"create_refund": "refunds", "create_ticket": "support-tickets"}
