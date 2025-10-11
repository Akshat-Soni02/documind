const sinon = require('sinon');

// Mock storeModel for isolation
const mockStoreModel = {
    stores: [], // Will be reset in beforeEach
    nextId: 1, // Will be reset in beforeEach
    storeSchema: {
        name: { required: true, type: 'string', minLength: 2, maxLength: 100 },
        description: { required: false, type: 'string', maxLength: 500 },
        address: { required: true, type: 'string', minLength: 10, maxLength: 200 },
        phone: { required: true, type: 'string', pattern: /^[\+]?[1-9][\d]{0,15}$/ },
        email: { required: true, type: 'string', pattern: /^[^\s@]+@[^\s@]+\.[^\s@]+$/ },
        category: { required: true, type: 'string', enum: ['electronics', 'fashion', 'food', 'books', 'sports', 'home', 'beauty', 'automotive', 'other'] },
        status: { required: false, type: 'string', enum: ['active', 'inactive', 'suspended'] },
        rating: { required: false, type: 'number', min: 0, max: 5 },
        ownerId: { required: true, type: 'number', min: 1 }
    }
};

// Temporarily override require to inject our mock
let originalRequire;
function mockRequire(moduleName) {
    if (moduleName === '../models/storeModel') {
        return mockStoreModel;
    }
    return originalRequire(moduleName);
}

describe('storeService', () => {
    let storeService;
    let sandbox;

    before(() => {
        // Store original require and set up mock
        originalRequire = require;
        Object.defineProperty(global, 'require', {
            value: mockRequire,
            configurable: true
        });
        storeService = require('../../services/storeService');
    });

    after(() => {
        // Restore original require
        Object.defineProperty(global, 'require', {
            value: originalRequire
        });
    });

    beforeEach(() => {
        sandbox = sinon.createSandbox();
        // Reset mockStoreModel state for each test
        mockStoreModel.stores.length = 0;
        mockStoreModel.nextId = 1;
        mockStoreModel.stores.push(
            { id: 1, name: "TechMart", description: "Electronics", address: "123 Tech St", phone: "+15550100", email: "tech@example.com", category: "electronics", status: "active", rating: 4.5, ownerId: 1, createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() },
            { id: 2, name: "FashionForward", description: "Clothing", address: "456 Fashion Ave", phone: "+15550200", email: "fashion@example.com", category: "fashion", status: "active", rating: 4.2, ownerId: 2, createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() }
        );
        mockStoreModel.nextId = 3;
        // Stub console.error to prevent pollution during error tests
        sandbox.stub(console, 'error');
    });

    afterEach(() => {
        sandbox.restore();
    });

    describe('validateStore', () => {
        it('should return isValid true for valid store data', () => {
            const storeData = { name: 'New Store', description: 'Desc', address: '123 Main St, Anytown, USA 12345', phone: '+12345678901', email: 'new@example.com', category: 'food', ownerId: 3 };
            const result = storeService.validateStore(storeData);
            assert.strictEqual(result.isValid, true);
            assert.strictEqual(result.errors.length, 0);
        });

        it('should return isValid false and errors for missing required fields', () => {
            const storeData = { email: 'invalid@example.com' }; // Missing name, address, phone, category, ownerId
            const result = storeService.validateStore(storeData);
            assert.strictEqual(result.isValid, false);
            assert.ok(result.errors.includes('name is required'));
            assert.ok(result.errors.includes('address is required'));
            assert.ok(result.errors.includes('phone is required'));
            assert.ok(result.errors.includes('category is required'));
            assert.ok(result.errors.includes('ownerId is required'));
        });

        it('should return isValid false and errors for invalid email format', () => {
            const storeData = { name: 'Test Store', description: 'Desc', address: '123 Main St, Anytown, USA 12345', phone: '+12345678901', email: 'invalid-email', category: 'food', ownerId: 3 };
            const result = storeService.validateStore(storeData);
            assert.strictEqual(result.isValid, false);
            assert.ok(result.errors.includes('email has invalid format'));
        });

        it('should return isValid false and errors for name too short', () => {
            const storeData = { name: 'A', description: 'Desc', address: '123 Main St, Anytown, USA 12345', phone: '+12345678901', email: 'test@example.com', category: 'food', ownerId: 3 };
            const result = storeService.validateStore(storeData);
            assert.strictEqual(result.isValid, false);
            assert.ok(result.errors.includes('name must be at least 2 characters long'));
        });

        it('should return isValid false and errors for invalid category', () => {
            const storeData = { name: 'Test Store', description: 'Desc', address: '123 Main St, Anytown, USA 12345', phone: '+12345678901', email: 'test@example.com', category: 'invalid', ownerId: 3 };
            const result = storeService.validateStore(storeData);
            assert.strictEqual(result.isValid, false);
            assert.ok(result.errors.includes('category must be one of: electronics, fashion, food, books, sports, home, beauty, automotive, other'));
        });

        it('should return isValid true for partial update with valid data', () => {
            const updateData = { rating: 5, status: 'suspended' };
            const result = storeService.validateStore(updateData, true); // isUpdate = true
            assert.strictEqual(result.isValid, true);
            assert.strictEqual(result.errors.length, 0);
        });

        it('should return isValid false for partial update with invalid data', () => {
            const updateData = { rating: 6 }; // invalid rating
            const result = storeService.validateStore(updateData, true);
            assert.strictEqual(result.isValid, false);
            assert.ok(result.errors.includes('rating must be no more than 5'));
        });
    });

    describe('emailExists', () => {
        it('should return true if email exists for a new store', () => {
            assert.strictEqual(storeService.emailExists('tech@example.com'), true);
        });

        it('should return false if email does not exist', () => {
            assert.strictEqual(storeService.emailExists('nonexistent@example.com'), false);
        });

        it('should return false if email exists but belongs to excluded ID', () => {
            assert.strictEqual(storeService.emailExists('tech@example.com', 1), false); // TechMart's email, but exclude TechMart
        });

        it('should return true if email exists and belongs to another store (for update check)', () => {
            assert.strictEqual(storeService.emailExists('fashion@example.com', 1), true); // FashionForward's email, checking while updating TechMart
        });
    });

    describe('nameExists', () => {
        it('should return true if name exists for a new store', () => {
            assert.strictEqual(storeService.nameExists('TechMart'), true);
        });

        it('should return false if name does not exist', () => {
            assert.strictEqual(storeService.nameExists('NonExistent Store'), false);
        });

        it('should return false if name exists but belongs to excluded ID', () => {
            assert.strictEqual(storeService.nameExists('TechMart', 1), false); // TechMart's name, but exclude TechMart
        });

        it('should return true if name exists and belongs to another store (for update check)', () => {
            assert.strictEqual(storeService.nameExists('FashionForward', 1), true); // FashionForward's name, checking while updating TechMart
        });
    });

    describe('createStore', () => {
        it('should create a store with valid data', () => {
            const newStore = { name: 'New Store', description: 'Desc', address: '123 Main St, Anytown, USA 12345', phone: '+12345678901', email: 'new@example.com', category: 'food', ownerId: 3 };
            const result = storeService.createStore(newStore);
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.id, 3);
            assert.strictEqual(mockStoreModel.stores.length, 3);
            assert.strictEqual(mockStoreModel.stores[2].name, 'New Store');
        });

        it('should return an error if validation fails', () => {
            const invalidStore = { name: 'A', email: 'invalid@example.com' };
            const result = storeService.createStore(invalidStore);
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Validation failed');
            assert.ok(result.details.includes('name must be at least 2 characters long'));
            assert.strictEqual(mockStoreModel.stores.length, 2); // No new store added
        });

        it('should return an error if email already exists', () => {
            const existingEmailStore = { name: 'Another Store', description: 'Desc', address: '123 Main St, Anytown, USA 12345', phone: '+12345678901', email: 'tech@example.com', category: 'food', ownerId: 3 };
            const result = storeService.createStore(existingEmailStore);
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Email already exists');
            assert.strictEqual(mockStoreModel.stores.length, 2); // No new store added
        });

        it('should return an error if store name already exists', () => {
            const existingNameStore = { name: 'TechMart', description: 'Desc', address: '123 Main St, Anytown, USA 12345', phone: '+12345678901', email: 'another@example.com', category: 'food', ownerId: 3 };
            const result = storeService.createStore(existingNameStore);
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Store name already exists');
            assert.strictEqual(mockStoreModel.stores.length, 2); // No new store added
        });

        it('should set default status and rating if not provided', () => {
            const newStore = { name: 'Default Store', description: 'Desc', address: '123 Main St, Anytown, USA 12345', phone: '+12345678901', email: 'default@example.com', category: 'food', ownerId: 3 };
            const result = storeService.createStore(newStore);
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.status, 'active');
            assert.strictEqual(result.data.rating, 0);
        });
    });

    describe('getStores', () => {
        it('should return all stores if no ID is provided', () => {
            const result = storeService.getStores();
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 2);
            assert.strictEqual(result.data[0].name, 'TechMart');
        });

        it('should return a single store if a valid ID is provided', () => {
            const result = storeService.getStores(1);
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.name, 'TechMart');
        });

        it('should return an error if ID is not found', () => {
            const result = storeService.getStores(999);
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Store not found');
        });

        it('should handle string ID conversion', () => {
            const result = storeService.getStores('2');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.name, 'FashionForward');
        });
    });

    describe('updateStore', () => {
        it('should update an existing store with valid data', () => {
            const updateData = { name: 'TechMart Inc.', rating: 5 };
            const result = storeService.updateStore(1, updateData);
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.id, 1);
            assert.strictEqual(result.data.name, 'TechMart Inc.');
            assert.strictEqual(result.data.rating, 5);
            assert.ok(result.data.updatedAt > result.data.createdAt); // Check update timestamp
        });

        it('should return an error if store not found', () => {
            const updateData = { name: 'Non Existent' };
            const result = storeService.updateStore(999, updateData);
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Store not found');
        });

        it('should return an error if validation fails for update data', () => {
            const updateData = { name: 'A' }; // Too short
            const result = storeService.updateStore(1, updateData);
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Validation failed');
            assert.ok(result.details.includes('name must be at least 2 characters long'));
        });

        it('should return an error if updated email already exists by another store', () => {
            const updateData = { email: 'fashion@example.com' };
            const result = storeService.updateStore(1, updateData);
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Email already exists');
        });

        it('should allow updating with its own email', () => {
            const updateData = { name: 'TechMart Updated', email: 'tech@example.com' };
            const result = storeService.updateStore(1, updateData);
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.name, 'TechMart Updated');
            assert.strictEqual(result.data.email, 'tech@example.com');
        });

        it('should return an error if updated name already exists by another store', () => {
            const updateData = { name: 'FashionForward' };
            const result = storeService.updateStore(1, updateData);
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Store name already exists');
        });

        it('should allow updating with its own name', () => {
            const updateData = { description: 'Updated Description', name: 'TechMart' };
            const result = storeService.updateStore(1, updateData);
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.description, 'Updated Description');
            assert.strictEqual(result.data.name, 'TechMart');
        });
    });

    describe('deleteStore', () => {
        it('should delete an existing store', () => {
            const result = storeService.deleteStore(1);
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.message, 'Store deleted successfully');
            assert.strictEqual(result.data.id, 1);
            assert.strictEqual(mockStoreModel.stores.length, 1);
            assert.strictEqual(mockStoreModel.stores[0].name, 'FashionForward');
        });

        it('should return an error if store not found', () => {
            const result = storeService.deleteStore(999);
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Store not found');
            assert.strictEqual(mockStoreModel.stores.length, 2); // No store deleted
        });
    });

    describe('searchStores', () => {
        it('should return stores matching a name query', () => {
            const result = storeService.searchStores('tech');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 1);
            assert.strictEqual(result.data[0].name, 'TechMart');
            assert.strictEqual(result.count, 1);
        });

        it('should return stores matching a description query', () => {
            const result = storeService.searchStores('clothing');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 1);
            assert.strictEqual(result.data[0].name, 'FashionForward');
            assert.strictEqual(result.count, 1);
        });

        it('should return stores matching an address query', () => {
            const result = storeService.searchStores('123 Tech St');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 1);
            assert.strictEqual(result.data[0].name, 'TechMart');
            assert.strictEqual(result.count, 1);
        });

        it('should return stores matching a category query', () => {
            const result = storeService.searchStores('fashion');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 1);
            assert.strictEqual(result.data[0].name, 'FashionForward');
            assert.strictEqual(result.count, 1);
        });

        it('should return empty array if no stores match', () => {
            const result = storeService.searchStores('nonexistent');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 0);
            assert.strictEqual(result.count, 0);
        });

        it('should be case-insensitive', () => {
            const result = storeService.searchStores('FaSHioN');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 1);
            assert.strictEqual(result.data[0].name, 'FashionForward');
        });

        it('should return error if query is empty', () => {
            const result = storeService.searchStores('');
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Search query is required');
        });
    });

    describe('getStoresByCategory', () => {
        it('should return stores matching the category', () => {
            const result = storeService.getStoresByCategory('electronics');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 1);
            assert.strictEqual(result.data[0].name, 'TechMart');
            assert.strictEqual(result.count, 1);
            assert.strictEqual(result.category, 'electronics');
        });

        it('should return empty array if no stores match the category', () => {
            const result = storeService.getStoresByCategory('books');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 0);
            assert.strictEqual(result.count, 0);
        });

        it('should be case-insensitive', () => {
            const result = storeService.getStoresByCategory('ELECTRONICS');
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 1);
            assert.strictEqual(result.data[0].name, 'TechMart');
        });

        it('should return error if category is empty', () => {
            const result = storeService.getStoresByCategory('');
            assert.strictEqual(result.success, false);
            assert.strictEqual(result.error, 'Category is required');
        });
    });

    describe('getStoresByOwner', () => {
        it('should return stores matching the ownerId', () => {
            const result = storeService.getStoresByOwner(1);
            assert.strictEqual(result.success, true);
            assert.strictEqual(result.data.length, 1);
            assert.strictEqual(result.data[0].name, 'TechMart');
            assert.strictEqual(result.count, 1);
            assert.strictEqual(result.ownerId, 1);
        });
const assert = require('assert');
