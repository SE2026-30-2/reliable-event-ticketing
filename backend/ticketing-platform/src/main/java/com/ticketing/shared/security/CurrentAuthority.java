package com.ticketing.shared.security;

import java.util.List;

public record CurrentAuthority(String status, List<String> roles, boolean emailVerified) {
}
