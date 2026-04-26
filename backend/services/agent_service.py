from backend.integrations.woocommerce import SyncableProduct, WooCommerceSyncResult, woocommerce_client
from backend.models.agent import ProductOnboardingResult, ProductOnboardingSyncStatus
from backend.models.product import Product, ProductCreate
from backend.services.ai_service import ai_service
from backend.services.pim_service import pim_service


class AgentService:
    def _build_sync_status(
        self,
        sync_status_data: WooCommerceSyncResult,
    ) -> ProductOnboardingSyncStatus:
        if sync_status_data["status"] == "mocked":
            return ProductOnboardingSyncStatus(
                status=sync_status_data["status"],
                message=sync_status_data["message"],
                woocommerce_id=sync_status_data["woocommerce_id"],
                permalink=sync_status_data["permalink"],
            )

        if sync_status_data["status"] == "synced":
            return ProductOnboardingSyncStatus(
                status=sync_status_data["status"],
                woocommerce_id=sync_status_data["woocommerce_id"],
                permalink=sync_status_data["permalink"],
            )

        return ProductOnboardingSyncStatus(
            status=sync_status_data["status"],
            message=sync_status_data["message"],
        )

    def automate_product_onboarding(self, payload: ProductCreate) -> ProductOnboardingResult:
        steps: list[str] = []
        product_data = payload.model_dump()

        if not product_data.get("description"):
            product_data["description"] = ai_service.generate_product_description(product_data)
            steps.append("Generated AI product description.")
        else:
            steps.append("Used provided product description.")

        if not product_data.get("category"):
            product_data["category"] = pim_service.suggest_category(product_data)
            steps.append(f"Auto-categorized product as {product_data['category']}.")
        else:
            steps.append(f"Kept provided category {product_data['category']}.")

        product = Product(**pim_service.create_product(product_data, auto_describe=False))
        steps.append("Saved product and semantic embedding to MongoDB.")

        sync_status_data: WooCommerceSyncResult = {
            "status": "skipped",
            "message": "WooCommerce sync not requested.",
        }
        if payload.sync_to_woocommerce:
            syncable_product: SyncableProduct = {
                "name": product.name,
                "sku": product.sku,
                "price": product.price,
                "description": product.description,
                "category": product.category,
            }
            sync_status_data = woocommerce_client.sync_product(syncable_product)
            steps.append(f"WooCommerce sync result: {sync_status_data['status']}.")

        return ProductOnboardingResult(
            product=product,
            steps=steps,
            sync_status=self._build_sync_status(sync_status_data),
        )


agent_service = AgentService()
